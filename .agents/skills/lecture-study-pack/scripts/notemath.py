"""Conservative linear notation for Xmind's plain-text notes. Keep unfamiliar TeX whole."""
import re

SYMBOLS = dict(zip(
    "alpha beta gamma delta epsilon varepsilon eta theta lambda mu nu xi pi rho sigma tau phi varphi chi psi omega "
    "Delta Theta Lambda Xi Pi Sigma Phi Psi Omega".split(),
    "αβγδϵεηθλμνξπρστϕφχψωΔΘΛΞΠΣΦΨΩ"))
SYMBOLS.update(dict(zip(
    "times cdot sum prod int partial oplus odot perp ge geq le leq lt gt ne neq sim approx equiv succ succeq "
    "in mapsto subseteq leftarrow rightarrow to mid cap cup ldots cdots dots lceil rceil lvert rvert infty pm".split(),
    "×·∑∏∫∂⊕⊙⊥≥≥≤≤<>≠≠∼≈≡≻⪰∈↦⊆←→→∣∩∪…⋯…⌈⌉||∞±")))
SYMBOLS.update({"|": "‖", "{": "{", "}": "}", " ": " ", ",": " ", ";": " ", "!": "",
                "prime": "′", "quad": "  ", "qquad": "    ", "big": "", "left": "", "right": ""})
FNS = {"sup", "inf", "min", "max", "log", "ln", "exp", "sin", "cos", "det", "dim"}
SUP = dict(zip("0123456789+-=()niTH*", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱᵀᴴ⁎"))
SUB = dict(zip("0123456789+-=()ijklmnpstx", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ᵢⱼₖₗₘₙₚₛₜₓ"))
FIELDS = dict(zip("RCNZQ", "ℝℂℕℤℚ"))
FORMULA = re.compile(r"\\\((.*?)\\\)|\\\[(.*?)\\\]", re.S)


def linear(tex):
    """Handle only complete recognized expressions, never delete an unsupported operator."""
    def matrix(m):
        rows = [r.split("&") for r in m[1].split(r"\\")]
        if len({len(row) for row in rows}) != 1:
            raise ValueError
        if len(rows[0]) == 1 and len(rows) > 1:
            return "[" + ", ".join(linear(row[0]) for row in rows) + "]ᵀ"
        return "[" + ", ".join("[" + ", ".join(linear(x) for x in row) + "]" for row in rows) + "]"

    tex = re.sub(r"\\begin\{pmatrix\}(.*?)\\end\{pmatrix\}", matrix, tex, flags=re.S)
    tokens = re.findall(r"\\[a-zA-Z]+|\\.|.", tex, re.S)
    pos = 0

    def sequence(braced=False):
        nonlocal pos
        parts = []
        while pos < len(tokens) and tokens[pos] != "}":
            parts.append(atom())
        if braced:
            if pos == len(tokens):
                raise ValueError
            pos += 1
        return "".join(parts).strip()

    def arg():
        nonlocal pos
        while pos < len(tokens) and tokens[pos].isspace():
            pos += 1
        x = atom()
        if not x:
            raise ValueError
        return x

    def atom():
        nonlocal pos
        t = tokens[pos]
        pos += 1
        if t == "{":
            return sequence(True)
        if t in ("_", "^"):
            x = arg()
            table = SUB if t == "_" else SUP
            if t == "^" and x == "′":
                return x
            if all(c in table for c in x):
                return "".join(table[c] for c in x)
            return t + (x if len(x) == 1 else "(" + x + ")")
        if t in ("}", "&", "$", "%", "#", "~", "\\"):
            raise ValueError
        if not t.startswith("\\"):
            return t
        name = t[1:]
        if name in SYMBOLS:
            return SYMBOLS[name]
        if name in FNS:
            return name + (" " if pos < len(tokens) and tokens[pos].isalpha() else "")
        if name in ("operatorname", "mathrm"):
            return arg()
        if name == "mathbb":
            return FIELDS[arg()]
        if name in ("frac", "tfrac", "dfrac"):
            a, b = arg(), arg()
            def side(s):
                return s if len(s) == 1 or s.isdigit() else "(" + s + ")"
            return "(" + side(a) + "/" + side(b) + ")"
        if name == "sqrt":
            x = arg()
            if x == "[":
                raise ValueError
            return "√" + (x if len(x) == 1 else "(" + x + ")")
        if name in ("bar", "hat", "overline", "overrightarrow"):
            x = arg()
            if len(x) == 1:
                return x + {"bar": "̄", "hat": "̂", "overline": "̅", "overrightarrow": "⃗"}[name]
            return ("vec" if name == "overrightarrow" else name) + "(" + x + ")"
        if name == "binom":
            return "C(" + arg() + ", " + arg() + ")"
        if name == "overset" and arg() == "d" and arg() == "=":
            return " =ᵈ "
        raise ValueError

    result = sequence()
    if pos != len(tokens) or not result:
        raise ValueError
    return result


def plain_math(text):
    def convert(match):
        try:
            expr = linear(match[1] or match[2] or "")
            return ("\n" + expr + "\n") if match[2] else expr
        except (IndexError, ValueError, KeyError, RecursionError):
            return match[0]
    return FORMULA.sub(convert, text)
