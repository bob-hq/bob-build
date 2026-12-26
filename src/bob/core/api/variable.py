from typing import TYPE_CHECKING, Any

from bob.core.api.scope import DictionaryScope, Scope, ScopeStack

if TYPE_CHECKING:
    from bob.core.api.rule import Rule, RuleInput
    from bob.core.api.scoped_value import ScopedRule

NINJA_PROVIDED_VARIABLES = {"in", "in_newline", "out"}
NINJA_SPECIAL_VARIABLES = {
    *NINJA_PROVIDED_VARIABLES,
    "command",
    "depfile",
    "deps",
    "msvc_deps_prefix",
    "description",
    "dyndep",
    "generator",
    "pool",
    "restat",
    "rspfile",
    "rspfile_content",
}


class Variable:
    def __init__(self, name: str, *rules: "Rule[Any] | ScopedRule[Any]") -> None:
        if name in NINJA_SPECIAL_VARIABLES:
            raise ValueError(f'"{name}" is a special Ninja variable')

        for rule in rules:
            if name not in rule.variable_names:
                raise KeyError(name)

        self.rules: tuple[Rule[Any] | ScopedRule[Any], ...] = rules
        self.name: str = name

    def get(self) -> "RuleInput.Multiple":
        return self.rules[0].variables[self.name]

    def set(self, value: "RuleInput.Multiple") -> Scope:
        return ScopeStack(
            [DictionaryScope(rule.variables, {self.name: value}) for rule in self.rules]
        )

    def add(self, value: Any) -> Scope:
        return ScopeStack(
            [
                DictionaryScope(
                    rule.variables, {self.name: rule.variables[self.name] + value}
                )
                for rule in self.rules
            ]
        )
