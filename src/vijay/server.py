"""VIJAY HTTP Server — REST + WebSocket API."""

import argparse
import json
import time
import threading


_start_time = time.time()


def create_app(host="0.0.0.0", port=8000, log_level="info"):
    try:
        from flask import Flask, jsonify, request
        from flask_socketio import SocketIO, emit as sio_emit
    except ImportError:
        import sys
        print("Flask/SocketIO required: pip install flask flask-socketio")
        sys.exit(1)

    app = Flask(__name__)
    app.config["SECRET_KEY"] = "vijay-secret-key-change-me"
    socketio = SocketIO(app, cors_allowed_origins="*")

    from vijay.core.router import route, route_multi
    from vijay.core.registry import ToolRegistry

    @app.route("/api/command", methods=["POST"])
    def api_command():
        data = request.get_json(silent=True) or {}
        text = data.get("text", "")
        if not text:
            return jsonify({"error": "No text provided", "response": ""}), 400
        try:
            result = route_multi(text)
            return jsonify({"response": result, "text": text})
        except Exception as e:
            return jsonify({"error": str(e), "response": ""}), 500

    @app.route("/api/status", methods=["GET"])
    def api_status():
        tool_count = sum(1 for v in ToolRegistry.items() if isinstance(v, type))
        return jsonify({
            "name": "VIJAY",
            "version": "1.0.0",
            "uptime_seconds": int(time.time() - _start_time),
            "tools_registered": tool_count,
            "voice_active": True,
            "status": "online",
        })

    @app.route("/api/tools", methods=["GET"])
    def api_tools():
        tools = []
        for name, cls in ToolRegistry.items():
            if isinstance(cls, type) and hasattr(cls, "spec"):
                try:
                    inst = cls()
                    s = inst.spec
                    tools.append({
                        "name": s.name,
                        "description": s.description,
                        "priority": s.priority,
                        "timeout": s.timeout_seconds,
                        "requires_confirmation": s.requires_confirmation,
                    })
                except Exception:
                    pass
        return jsonify({"tools": tools, "count": len(tools)})

    @app.route("/api/command/<path:text>", methods=["GET"])
    def api_command_get(text):
        try:
            result = route_multi(text)
            return jsonify({"response": result, "text": text})
        except Exception as e:
            return jsonify({"error": str(e), "response": ""}), 500

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({"status": "ok", "uptime": int(time.time() - _start_time)})

    @socketio.on("command")
    def handle_ws_command(data):
        text = data.get("text", "")
        if text:
            result = route_multi(text)
            sio_emit("response", {"text": text, "response": result})

    @socketio.on("connect")
    def handle_connect():
        sio_emit("connected", {"message": "VIJAY WebSocket connected"})

    print(f"VIJAY HTTP server starting on {host}:{port}")
    print(f"  POST /api/command  — send text commands")
    print(f"  GET  /api/status   — system status")
    print(f"  GET  /api/tools    — list all tools")
    print(f"  WS   /ws           — WebSocket streaming")
    socketio.run(app, host=host, port=port, log_output=(log_level == "debug"),
                 allow_unsafe_werkzeug=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="VIJAY HTTP Server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    create_app(args.host, args.port, "debug" if args.debug else "info")
