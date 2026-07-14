"""RegistryBase — typed plugin system with class-level isolation."""

from typing import Any, Callable, Dict, List, TypeVar

T = TypeVar("T")


class RegistryError(Exception):
    pass


class RegistryBase:
    @classmethod
    def _storage(cls) -> Dict[str, Any]:
        attr = f"_registry_{cls.__name__}"
        if not hasattr(cls, attr):
            setattr(cls, attr, {})
        return getattr(cls, attr)

    @classmethod
    def register(cls, key: str) -> Callable:
        def decorator(val: T) -> T:
            storage = cls._storage()
            if key in storage:
                raise RegistryError(f"'{key}' already registered in {cls.__name__}")
            storage[key] = val
            return val
        return decorator

    @classmethod
    def register_value(cls, key: str, val: T) -> None:
        storage = cls._storage()
        if key in storage:
            raise RegistryError(f"'{key}' already registered in {cls.__name__}")
        storage[key] = val

    @classmethod
    def get(cls, key: str) -> T:
        storage = cls._storage()
        if key not in storage:
            raise RegistryError(f"'{key}' not found in {cls.__name__}")
        return storage[key]

    @classmethod
    def create(cls, key: str, *args, **kwargs) -> Any:
        entry = cls.get(key)
        if isinstance(entry, type):
            return entry(*args, **kwargs)
        return entry

    @classmethod
    def items(cls) -> List[tuple]:
        return list(cls._storage().items())

    @classmethod
    def keys(cls) -> List[str]:
        return list(cls._storage().keys())

    @classmethod
    def contains(cls, key: str) -> bool:
        return key in cls._storage()

    @classmethod
    def clear(cls) -> None:
        cls._storage().clear()


class EngineRegistry(RegistryBase):
    pass


class ToolRegistry(RegistryBase):
    pass
