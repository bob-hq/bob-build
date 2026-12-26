import os
import shlex
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Generic, Literal, TypeAlias, TypeVar, cast, overload

from bob.core.api.general import console
from bob.core.api.scope import ScopeStack
from bob.core.api.variable import NINJA_PROVIDED_VARIABLES, Variable
from bob.core.constants import BOB_BUILDDIR_SUBDIRECTORY
from bob.core.context import Context
from bob.core.external.ninja_syntax import escape as ninja_escape
from bob.core.utilities.fills import Template


@dataclass(frozen=True)
class FileTarget:
    path: Path


@dataclass(frozen=True)
class PhonyTarget:
    name: str


def _reject_strings(**arguments: object) -> None:
    for name, value in arguments.items():
        if isinstance(value, str):
            raise TypeError(f"`{name}` must be a list, not a string: {value!r}")


class RuleInput:
    Type: TypeAlias = str | Path | FileTarget | PhonyTarget
    Multiple: TypeAlias = Type | Sequence[Type]

    def __init__(self) -> None:
        raise NotImplementedError("RuleInput is a utility namespace")

    @overload
    @staticmethod
    def resolve(
        value: Type,
        /,
        *,
        srcdir_relative_paths: bool = True,
        convert_strings_to_paths: bool = True,
        path_only: Literal[False] = False,
        convert_to_string: Literal[False] = False,
        single: Literal[True] = True,
    ) -> Path | str: ...

    @overload
    @staticmethod
    def resolve(
        *values: Type,
        srcdir_relative_paths: bool = True,
        convert_strings_to_paths: bool = True,
        path_only: Literal[False] = False,
        convert_to_string: Literal[False] = False,
        single: Literal[False],
    ) -> list[Path | str]: ...

    @overload
    @staticmethod
    def resolve(
        value: Type,
        /,
        *,
        srcdir_relative_paths: bool = True,
        convert_strings_to_paths: bool = True,
        path_only: Literal[True],
        convert_to_string: Literal[False] = False,
        single: Literal[True] = True,
    ) -> Path: ...

    @overload
    @staticmethod
    def resolve(
        *values: Type,
        srcdir_relative_paths: bool = True,
        convert_strings_to_paths: bool = True,
        path_only: Literal[True],
        convert_to_string: Literal[False] = False,
        single: Literal[False],
    ) -> list[Path]: ...

    @overload
    @staticmethod
    def resolve(
        value: Type,
        /,
        *,
        srcdir_relative_paths: bool = True,
        convert_strings_to_paths: bool = True,
        path_only: bool = False,
        convert_to_string: Literal[True],
        single: Literal[True] = True,
    ) -> str: ...

    @overload
    @staticmethod
    def resolve(
        *values: Type,
        srcdir_relative_paths: bool = True,
        convert_strings_to_paths: bool = True,
        path_only: bool = False,
        convert_to_string: Literal[True],
        single: Literal[False],
    ) -> list[str]: ...

    @staticmethod
    def resolve(
        *values: Type,
        srcdir_relative_paths: bool = True,
        convert_strings_to_paths: bool = True,
        path_only: bool = False,
        convert_to_string: bool = False,
        single: bool = True,
    ) -> Path | str | list[str] | list[Path] | list[Path | str]:
        context = Context.current()
        result: list[Path | str] = []

        if single:
            assert len(values) == 1

        for value in values:
            if isinstance(value, str) and convert_strings_to_paths:
                value = Path(value)

            if isinstance(value, Path) and srcdir_relative_paths:
                value = context.current_src_subdir / value

            if isinstance(value, FileTarget):
                value = value.path

            if isinstance(value, PhonyTarget):
                value = value.name

            if path_only and not isinstance(value, Path):
                raise ValueError(f"Failed to resolve {value}")

            if convert_to_string:
                value = str(value)

            if single:
                return value

            result.append(value)

        return result

    @staticmethod
    def id(
        value: Type,
        sep: str = os.path.sep,
    ) -> str:
        context = Context.current()

        if isinstance(value, str):
            value = Path(value)

        if isinstance(value, Path):
            value = context.current_src_subdir / value

        if isinstance(value, Path):
            return sep.join(
                ("src", str(value))
                if not value.is_absolute()
                else ("abssrc", str(value).removeprefix("/"))
            )
        elif isinstance(value, FileTarget):
            value = value.path
            return sep.join(("built", str(value.relative_to(context.builddir))))
        else:
            return sep.join(("phony", value.name))


OutputType = TypeVar("OutputType", bound=FileTarget | list[FileTarget])


class Rule(Generic[OutputType]):
    @overload
    def __init__(
        self: "Rule[FileTarget]",
        command: str,
        *,
        depfile: str | None = None,
        deps: str | None = None,
        description: str | None = None,
        restat: bool = False,
        generator: bool = False,
        pool: str | None = None,
        always: bool = False,
        compile_command: str | None = None,
        single_input: bool = False,
        single_output: Literal[True] = True,
        variables: Mapping[str, RuleInput.Multiple] | None = None,
        implicit: Sequence[RuleInput.Type] | None = None,
        order_only: Sequence[RuleInput.Type] | None = None,
        implicit_outputs: Sequence[str | Path] | None = None,
        rspfile: str | None = None,
        rspfile_content: str | None = None,
    ) -> None: ...

    @overload
    def __init__(
        self: "Rule[list[FileTarget]]",
        command: str,
        *,
        depfile: str | None = None,
        deps: str | None = None,
        description: str | None = None,
        restat: bool = False,
        generator: bool = False,
        pool: str | None = None,
        always: bool = False,
        compile_command: str | None = None,
        single_input: bool = False,
        single_output: Literal[False],
        variables: Mapping[str, RuleInput.Multiple] | None = None,
        implicit: Sequence[RuleInput.Type] | None = None,
        order_only: Sequence[RuleInput.Type] | None = None,
        implicit_outputs: Sequence[str | Path] | None = None,
        rspfile: str | None = None,
        rspfile_content: str | None = None,
    ) -> None: ...

    def __init__(
        self,
        command: str,
        *,
        depfile: str | None = None,
        deps: str | None = None,
        description: str | None = None,
        restat: bool = False,
        generator: bool = False,
        pool: str | None = None,
        always: bool = False,
        compile_command: str | None = None,
        single_input: bool = False,
        single_output: bool = True,
        variables: Mapping[str, RuleInput.Multiple] | None = None,
        implicit: Sequence[RuleInput.Type] | None = None,
        order_only: Sequence[RuleInput.Type] | None = None,
        implicit_outputs: Sequence[str | Path] | None = None,
        rspfile: str | None = None,
        rspfile_content: str | None = None,
    ):
        from bob.core.api.scoped_value import ScopedValue

        _reject_strings(
            implicit=implicit, order_only=order_only, implicit_outputs=implicit_outputs
        )

        context = Context.current()

        rule_index = context.variables.get("rule_index", 1)
        context.variables["rule_index"] = rule_index + 1

        name = f"bob-{rule_index}"
        if description is not None:
            name = "".join(c for c in description.lower() if c.isalnum()) + "-" + name
            description += " $out"

        assert (rspfile is None) == (rspfile_content is None), (
            "When using response files, you must specify both `rspfile` and `rspfile_content`"
        )

        command_template = Template(command)
        depfile_template = Template(depfile) if depfile is not None else None
        description_template = (
            Template(description) if description is not None else None
        )
        compile_command_template = (
            Template(compile_command) if compile_command is not None else None
        )
        rspfile_template = Template(rspfile) if rspfile is not None else None
        rspfile_content_template = (
            Template(rspfile_content) if rspfile_content is not None else None
        )

        variable_names: set[str] = set()
        for template_name, template in (
            ("command", command_template),
            ("depfile", depfile_template),
            ("description", description_template),
            ("compile command", compile_command_template),
            ("rspfile", rspfile_template),
            ("rspfile content", rspfile_content_template),
        ):
            if template is None:
                continue

            if not template.is_valid():
                raise ValueError(f"Invalid {template_name}: {template.template!r}")

            variable_names.update(template.get_identifiers())

        self.name = name
        self.command = command_template
        self.depfile = Template(depfile) if depfile is not None else None
        self.variable_names = variable_names
        self.variables: dict[str, RuleInput.Multiple] = {}
        self.has_compile_command = compile_command is not None
        self.single_input = single_input
        self.single_output = single_output
        self.always = always
        self.implicit = ScopedValue(list(implicit or []))
        self.order_only = ScopedValue(list(order_only or []))
        self.implicit_outputs = ScopedValue(list(implicit_outputs or []))
        self.has_depfile = depfile is not None
        self.has_rspfile = rspfile is not None

        for key, value in (variables or {}).items():
            variable = self[key]
            self.variables[variable.name] = value

        assert context.writer is not None
        assert context.compdb_writer is not None
        context.writer.rule(
            name=name,
            command=command,
            description=description,
            depfile=depfile,
            generator=generator,
            pool=pool,
            restat=restat,
            deps=deps,
            rspfile=rspfile,
            rspfile_content=rspfile_content,
        )
        context.writer.newline()
        if compile_command is not None:
            context.compdb_writer.rule(name=name, command=compile_command)

    def __getitem__(self, name: str) -> Variable:
        return Variable(name, self)

    @overload
    def build(
        self,
        *outputs: str | Path,
        inputs: Sequence[RuleInput.Type] | None = None,
        implicit: Sequence[RuleInput.Type] | None = None,
        order_only: Sequence[RuleInput.Type] | None = None,
        implicit_outputs: Sequence[str | Path] | None = None,
        pool: str | None = None,
        dyndep: str | None = None,
        variables: Mapping[str, RuleInput.Multiple] | None = None,
        return_all_outputs: Literal[False] = False,
    ) -> OutputType: ...

    @overload
    def build(
        self,
        *outputs: str | Path,
        inputs: Sequence[RuleInput.Type] | None = None,
        implicit: Sequence[RuleInput.Type] | None = None,
        order_only: Sequence[RuleInput.Type] | None = None,
        implicit_outputs: Sequence[str | Path] | None = None,
        pool: str | None = None,
        dyndep: str | None = None,
        variables: Mapping[str, RuleInput.Multiple] | None = None,
        return_all_outputs: Literal[True],
    ) -> tuple[list[FileTarget], list[FileTarget]]: ...

    @overload
    def build(
        self,
        *outputs: str | Path,
        inputs: Sequence[RuleInput.Type] | None = None,
        implicit: Sequence[RuleInput.Type] | None = None,
        order_only: Sequence[RuleInput.Type] | None = None,
        implicit_outputs: Sequence[str | Path] | None = None,
        pool: str | None = None,
        dyndep: str | None = None,
        variables: Mapping[str, RuleInput.Multiple] | None = None,
        return_all_outputs: bool,
    ) -> OutputType | tuple[list[FileTarget], list[FileTarget]]: ...

    def build(
        self,
        *outputs: str | Path,
        inputs: Sequence[RuleInput.Type] | None = None,
        implicit: Sequence[RuleInput.Type] | None = None,
        order_only: Sequence[RuleInput.Type] | None = None,
        implicit_outputs: Sequence[str | Path] | None = None,
        pool: str | None = None,
        dyndep: str | None = None,
        variables: Mapping[str, RuleInput.Multiple] | None = None,
        return_all_outputs: bool = False,
    ) -> OutputType | tuple[list[FileTarget], list[FileTarget]]:
        _reject_strings(
            inputs=inputs,
            implicit=implicit,
            order_only=order_only,
            implicit_outputs=implicit_outputs,
        )

        if self.single_output and len(outputs) != 1:
            raise ValueError("Expected a single output!")

        if len(outputs) == 0:
            raise ValueError("Expected at least one output!")

        if self.single_input and (inputs is None or len(inputs) != 1):
            raise ValueError("Expected a single input!")

        provided_variables = set(NINJA_PROVIDED_VARIABLES)
        if self.has_depfile:
            provided_variables.add("depfile")
        if self.has_rspfile:
            provided_variables.add("rspfile")

        with ScopeStack(
            [self[key].set(value) for key, value in (variables or {}).items()]
        ):
            for variable in self.variable_names:
                if (
                    variable not in provided_variables
                    and variable not in self.variables
                ):
                    raise ValueError(f'Variable "{variable}" is uninitialized')

            context = Context.current()

            substitution_variables: dict[str, str] = {}
            if self.single_input:
                assert inputs is not None
                substitution_variables["in"] = RuleInput.resolve(
                    inputs[0], convert_to_string=True
                )
            if self.single_output:
                assert outputs is not None
                substitution_variables["out"] = str(
                    context.builddir / context.current_build_subdir / str(outputs[0])
                )

            resolved_outputs = [
                context.builddir / context.current_build_subdir / output
                for output in outputs
            ]
            resolved_implicit_outputs = [
                context.builddir / context.current_build_subdir / implicit_output
                for implicit_output in (implicit_outputs or [])
            ] + [
                Rule._resolve_implicit_output(
                    p,
                    substitution_variables,
                    context.builddir / context.current_build_subdir,
                )
                for p in self.implicit_outputs.get(required=True)
            ]

            if not context.allow_build_outside_builddir:
                for output in resolved_outputs + resolved_implicit_outputs:
                    if context.builddir.resolve() not in output.resolve().parents:
                        raise ValueError(
                            f"Refusing to build {output} outside of the build directory"
                        )

            resolved_variables: dict[str, str | list[str] | None] = {
                key: shlex.join(
                    ninja_escape(
                        RuleInput.resolve(
                            v,
                            srcdir_relative_paths=False,
                            convert_strings_to_paths=False,
                            convert_to_string=True,
                        )
                    )
                    for v in value
                )
                if not isinstance(value, RuleInput.Type)
                else ninja_escape(value)
                if isinstance(value, str)
                else shlex.quote(
                    ninja_escape(
                        RuleInput.resolve(
                            value,
                            srcdir_relative_paths=False,
                            convert_strings_to_paths=False,
                            convert_to_string=True,
                        )
                    )
                )
                for key, value in self.variables.items()
            }

            if self.always:
                assert context.always is not None
                implicit = [*(implicit or ()), context.always]

            resolved_inputs = (
                RuleInput.resolve(
                    *inputs,
                    convert_strings_to_paths=True,
                    convert_to_string=True,
                    single=False,
                )
                if inputs is not None
                else None
            )
            resolved_implicit = RuleInput.resolve(
                *(implicit or []),
                convert_strings_to_paths=True,
                convert_to_string=True,
                single=False,
            ) + [
                Rule._resolve_dependency(p, substitution_variables)
                for p in self.implicit.get(required=True)
            ]
            resolved_order_only = RuleInput.resolve(
                *(order_only or []),
                convert_strings_to_paths=True,
                convert_to_string=True,
                single=False,
            ) + [
                Rule._resolve_dependency(p, substitution_variables)
                for p in self.order_only.get(required=True)
            ]
            str_resolved_outputs = [str(output) for output in resolved_outputs]
            str_resolved_implicit_outputs = [
                str(implicit_output) for implicit_output in resolved_implicit_outputs
            ]

            assert context.writer is not None
            assert context.compdb_writer is not None
            context.writer.build(
                outputs=str_resolved_outputs,
                rule=self.name,
                inputs=resolved_inputs,
                implicit=resolved_implicit,
                order_only=resolved_order_only,
                variables=resolved_variables,
                implicit_outputs=str_resolved_implicit_outputs,
                pool=pool,
                dyndep=dyndep,
            )

            if self.has_compile_command:
                context.compdb_writer.build(
                    outputs=str_resolved_outputs,
                    rule=self.name,
                    inputs=resolved_inputs,
                    implicit=resolved_implicit,
                    order_only=resolved_order_only,
                    variables=resolved_variables,
                    implicit_outputs=str_resolved_implicit_outputs,
                    pool=pool,
                    dyndep=dyndep,
                )
            else:
                context.compdb_writer.build(
                    outputs=str_resolved_outputs,
                    rule="phony",
                    inputs=resolved_inputs,
                    implicit=resolved_implicit,
                    order_only=resolved_order_only,
                    implicit_outputs=str_resolved_implicit_outputs,
                )

            if return_all_outputs:
                return (
                    [FileTarget(output) for output in resolved_outputs],
                    [FileTarget(output) for output in resolved_implicit_outputs],
                )

            if self.single_output:
                return cast(OutputType, FileTarget(resolved_outputs[0]))
            else:
                return cast(
                    OutputType, [FileTarget(output) for output in resolved_outputs]
                )

    @staticmethod
    def _resolve_dependency(
        value: RuleInput.Type, substitutions: Mapping[str, str]
    ) -> str:
        expanded = (
            Rule._expand_template(value, substitutions)
            if isinstance(value, str)
            else value
        )
        return RuleInput.resolve(
            expanded, convert_strings_to_paths=False, convert_to_string=True
        )

    @staticmethod
    def _resolve_implicit_output(
        value: str | Path, substitutions: Mapping[str, str], directory: Path
    ) -> Path:
        expanded = (
            Rule._expand_template(value, substitutions)
            if isinstance(value, str)
            else value
        )
        if isinstance(expanded, str):
            return Path(expanded)

        return directory / expanded

    @staticmethod
    def _expand_template(value: str, substitutions: Mapping[str, str]) -> str | Path:
        expanded = Template(value).safe_substitute(substitutions)
        if Template(value).get_identifiers():
            return expanded

        return Path(expanded)


def phony(name: str, inputs: Sequence[RuleInput.Type] | None = None) -> PhonyTarget:
    _reject_strings(inputs=inputs)

    context = Context.current()

    resolved_inputs = (
        RuleInput.resolve(
            *inputs,
            convert_strings_to_paths=True,
            convert_to_string=True,
            single=False,
        )
        if inputs is not None
        else None
    )

    assert context.writer is not None
    context.writer.build(
        [name],
        rule="phony",
        inputs=resolved_inputs,
    )

    assert context.compdb_writer is not None
    context.compdb_writer.build([name], rule="phony", inputs=resolved_inputs)

    return PhonyTarget(name)


# TODO: change check to True by default in 0.2
def shell_output_rule(
    command: str,
    pool: str | None = None,
    single_input: bool = False,
    check: bool = False,
) -> Rule[FileTarget]:
    return Rule(
        command=f"({command}) > $out.new {'&&' if check else ';'} {{ cmp -s -- $out $out.new || mv -- $out.new $out; }}; status=$$?; rm -f -- $out.new; exit $$status",
        description="SHELL",
        restat=True,
        pool=pool,
        always=True,
        single_input=single_input,
    )


@overload
def shell(
    command: str,
    text: Literal[True] = True,
    check: bool = True,
    strip: bool = False,
    pool: str | None = None,
) -> str: ...


@overload
def shell(
    command: str,
    text: Literal[False],
    check: bool = True,
    strip: bool = False,
    pool: str | None = None,
) -> bytes: ...


# TODO: change strip to True by default in 0.2
def shell(
    command: str,
    text: bool = True,
    check: bool = True,
    strip: bool = False,
    pool: str | None = None,
) -> str | bytes:
    context = Context.current()

    shell_index = context.variables.get("shell_index", 1)
    if not isinstance(shell_index, int):
        raise TypeError("The variable 'shell_index' must be an int")
    context.variables["shell_index"] = shell_index + 1

    name = BOB_BUILDDIR_SUBDIRECTORY / f"bob-shell-output-{shell_index}"
    tracked_command = f"/bin/sh -c {shlex.quote(command)}; printf '\\n%s\\n' $?"

    generated = shell_output_rule(ninja_escape(tracked_command), pool=pool).build(name)

    context.configure_implicit_dependencies.add(generated)

    with console():
        p = subprocess.run(
            tracked_command,
            shell=True,
            check=False,
            stdout=subprocess.PIPE,
            close_fds=False,
        )

    output_file = generated.path.resolve()
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_bytes(p.stdout)

    output, _, returncode = p.stdout.removesuffix(b"\n").rpartition(b"\n")
    if check and returncode != b"0":
        raise ValueError(f'"{command}" exited with return code {returncode.decode()}')

    if strip:
        output = output.strip()

    if text:
        return output.decode()

    return output
