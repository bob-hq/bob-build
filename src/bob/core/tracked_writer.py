from io import TextIOWrapper

from bob.core.external.ninja_syntax import Writer, as_list


class TrackedWriter(Writer):
    def __init__(self, output: TextIOWrapper, width: int) -> None:
        super().__init__(output, width)
        self.outputs: set[str] = set()
        self.inputs: set[str] = set()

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
        self.outputs.update(as_list(outputs), as_list(implicit_outputs))
        self.inputs.update(as_list(inputs), as_list(implicit), as_list(order_only))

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
