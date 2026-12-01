"""A small, bounded XML tree that remembers line numbers.

Document type definitions are refused. Without one, a file cannot declare
entities, so neither external entities nor entity expansion are possible.
"""

from xml.parsers import expat

from finance_overview.config import ImportLimits
from finance_overview.statements import Location, Problem, StatementFileError

NAMESPACE_SEPARATOR = "}"
# Banks may add any content here, in any namespace. It is not read.
SUPPLEMENTARY_DATA = "SplmtryData"


class Element:
    __slots__ = ("name", "line", "attributes", "parent", "children", "_text")

    def __init__(
        self,
        name: str,
        line: int,
        attributes: dict[str, str],
        parent: "Element | None",
    ) -> None:
        self.name = name
        self.line = line
        self.attributes = attributes
        self.parent = parent
        self.children: list[Element] = []
        self._text: list[str] = []

    def append_text(self, text: str) -> None:
        self._text.append(text)

    # The methods below are called with names that the parser knows, so that the
    # element path of an error never quotes the file.
    def all(self, name: str) -> list["Element"]:
        return [child for child in self.children if child.name == name]

    def find(self, *names: str) -> "Element | None":
        """The element at this path, which may occur at most once."""
        element = self
        for name in names:
            found = element.all(name)
            if not found:
                return None
            if len(found) > 1:
                raise found[1].error(Problem.DUPLICATE_ELEMENT)
            element = found[0]
        return element

    def require(self, *names: str) -> "Element":
        element = self
        for name in names:
            child = element.find(name)
            if child is None:
                raise StatementFileError(
                    Problem.MISSING_ELEMENT,
                    Location(line=element.line, element=f"{element.path}/{name}"),
                )
            element = child
        return element

    @property
    def value(self) -> str:
        return "".join(self._text).strip()

    def text(self, *names: str) -> str | None:
        """The trimmed text at this path; `None` if absent or empty."""
        element = self.find(*names)
        return None if element is None else element.value or None

    @property
    def path(self) -> str:
        names = []
        element: Element | None = self
        while element is not None:
            names.append(element.name)
            element = element.parent
        return "/".join(reversed(names))

    def error(self, problem: Problem) -> StatementFileError:
        return StatementFileError(problem, Location(line=self.line, element=self.path))


class XmlDocument:
    def __init__(
        self, root: Element, namespace: str, collected: dict[str, list[Element]]
    ) -> None:
        self.root = root
        self.namespace = namespace
        # Every element of the requested names, wherever it is in the document.
        self.collected = collected


def read_xml(
    data: bytes, limits: ImportLimits, collect: tuple[str, ...] = ()
) -> XmlDocument:
    """Parse a whole file into elements.

    All elements must be in the namespace of the root: an element in another one
    would otherwise be skipped without notice.
    """
    if len(data) > limits.max_file_bytes:
        raise StatementFileError(Problem.FILE_TOO_LARGE)

    parser = expat.ParserCreate(namespace_separator=NAMESPACE_SEPARATOR)
    parser.buffer_text = True
    root: Element | None = None
    current: Element | None = None
    namespace = ""
    collected: dict[str, list[Element]] = {name: [] for name in collect}
    elements = 0
    depth = 0
    # Depth at which supplementary data started, while inside it.
    skipped_from: int | None = None

    def here(problem: Problem) -> StatementFileError:
        return StatementFileError(problem, Location(line=parser.CurrentLineNumber))

    def start(qualified: str, attributes: dict[str, str]) -> None:
        nonlocal root, current, namespace, elements, depth, skipped_from
        elements += 1
        depth += 1
        if elements > limits.max_elements or depth > limits.max_depth:
            raise here(Problem.TOO_COMPLEX)
        if skipped_from is not None:
            return
        uri, _, name = qualified.rpartition(NAMESPACE_SEPARATOR)
        if root is None:
            namespace = uri
        elif uri != namespace:
            raise here(Problem.UNEXPECTED_ELEMENT)
        if name == SUPPLEMENTARY_DATA:
            skipped_from = depth
            return
        element = Element(name, parser.CurrentLineNumber, attributes, current)
        if name in collected:
            collected[name].append(element)
        if current is None:
            root = element
        else:
            current.children.append(element)
        current = element

    def end(_: str) -> None:
        nonlocal current, depth, skipped_from
        if skipped_from is None:
            assert current is not None  # noqa: S101 - expat pairs the calls
            current = current.parent
        elif skipped_from == depth:
            skipped_from = None
        depth -= 1

    def text(content: str) -> None:
        if skipped_from is None and current is not None:
            current.append_text(content)

    def refuse_doctype(*_: object) -> None:
        raise here(Problem.DTD_NOT_ALLOWED)

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = text
    parser.StartDoctypeDeclHandler = refuse_doctype
    try:
        parser.Parse(data, True)
    except expat.ExpatError as error:
        location = Location(line=error.lineno, column=error.offset + 1)
        raise StatementFileError(Problem.NOT_WELL_FORMED, location) from None
    # Raised for an encoding that Python does not know or expat cannot use.
    except (LookupError, ValueError):
        raise here(Problem.NOT_WELL_FORMED) from None

    if root is None:
        raise here(Problem.NOT_WELL_FORMED)
    return XmlDocument(root, namespace, collected)
