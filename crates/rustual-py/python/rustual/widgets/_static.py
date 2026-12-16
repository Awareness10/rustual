from __future__ import annotations

from typing import Any, ClassVar

from .._rich import is_rich_renderable
from ..content import Content, to_markup
from ..widget import _NATIVE_CLASSES, Widget


class Static(Widget):
    """Displays content (markup by default); change it with :meth:`update`."""

    _rs_kind: ClassVar[str] = "Static"
    _rs_framework: ClassVar[bool] = True

    def __init__(
        self,
        content: Any = "",
        *,
        expand: bool = False,
        shrink: bool = False,
        markup: bool = True,
        name: str | None = None,
        id: str | None = None,
        classes: str | None = None,
        disabled: bool = False,
    ) -> None:
        super().__init__(name=name, id=id, classes=classes, disabled=disabled, markup=markup)
        self._content = content
        if is_rich_renderable(content):
            self._rs_kw = {"content": "", "markup": False, "rich": content}
        else:
            text, is_markup = to_markup(content, markup)
            self._rs_kw = {"content": text, "markup": is_markup}

    def update(self, content: Any = "", *, layout: bool = True) -> None:
        """Replace the content (markup string, ``Content`` or Rich ``Text``)."""
        self._content = content
        if is_rich_renderable(content):
            if self.is_mounted:
                self._native_call("update_rich", content)
            else:
                self._rs_kw.update(content="", markup=False, rich=content)
            return
        text, is_markup = to_markup(content, self.__dict__.get("_markup", True))
        if self.is_mounted:
            self._native_call("update", text, is_markup)
        else:
            self._rs_kw.update(content=text, markup=is_markup, rich=None)

    @property
    def content(self) -> Any:
        return self.__dict__.get("_content", "")

    def render(self) -> Any:
        """The content as Textual's ``Static.render`` gives it: markup strings parsed into
        ``Content`` (so ``str()`` is the plain text), anything else as is."""
        content = self.content
        if isinstance(content, str):
            markup = self.__dict__.get("_markup", True)
            return Content.from_markup(content) if markup else Content(content)
        return content

    render._rs_native = True  # type: ignore[attr-defined]

    @property
    def renderable(self) -> Any:
        return self.content

    @property
    def visual(self) -> Any:
        return self.content


_NATIVE_CLASSES["Static"] = Static
