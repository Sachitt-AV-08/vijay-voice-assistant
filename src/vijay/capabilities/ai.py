"""AI capability — routes to backend bridge."""

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


@ToolRegistry.register("ai")
class AITool(BaseTool):
    tool_id = "ai"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="ai",
            description="AI integration — chat, ask questions",
            priority=90,
            timeout_seconds=30,
            metadata={"keywords": ["ai", "ask ai", "tell me", "brain"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "")
        from vijay.coda_bridge import get_bridge
        bridge = get_bridge()
        try:
            result = bridge.process(text)
            return ToolResult(success=True, output=str(result))
        except Exception as e:
            return ToolResult(success=False, output=f"AI error: {e}")
