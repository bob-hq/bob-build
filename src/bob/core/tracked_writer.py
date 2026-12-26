import os
from io import TextIOWrapper

from typing_extensions import override

from bob.core.external.ninja_syntax import Writer, as_list


class TrackedWriter(Writer):
    def __init__(self, output: TextIOWrapper, width: int) -> None:
        super().__init__(output, width)
        self.outputs: set[str] = set()
        self.inputs: set[str] = set()

    @override
    def build(
        self,
        outputs: str | list[str],
        rule: str,
        inputs: str | list[str] | None = None,
        implicit: str | list[str] | None = None,
        order_only: str | list[str] | None = None,
        variables: list[tuple[str, str | list[str] | None]]
        | dict[str, str | list[str] | None]
        | None = None,
        implicit_outputs: str | list[str] | None = None,
        pool: str | None = None,
        dyndep: str | None = None,
    ) -> list[str]:
        outputs = self._normalize(outputs)
        inputs = self._normalize(inputs)
        implicit = self._normalize(implicit)
        order_only = self._normalize(order_only)
        implicit_outputs = self._normalize(implicit_outputs)

        self.outputs.update(outputs, implicit_outputs)
        self.inputs.update(inputs, implicit, order_only)

        return super().build(
            outputs,
            rule,
            inputs=inputs,
            implicit=implicit,
            order_only=order_only,
            variables=variables,
            implicit_outputs=implicit_outputs,
            pool=pool,
            dyndep=dyndep,
        )

    def roots(self) -> set[str]:
        return self.outputs - self.inputs

    @staticmethod
    def _normalize(paths: str | list[str] | None) -> list[str]:
        for path in as_list(paths):
            if "|" in path:
                raise ValueError(f"Ninja can't express the path {path!r}")

        return list(dict.fromkeys(os.path.normpath(path) for path in as_list(paths)))
