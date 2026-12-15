"""Equations for SSPL Salary Calculation, e.g. "MONTHLY / DAYS * PAYDAYS".

Same language as the Suggest panel (frontend/src/utils/suggestFormula.js): numbers,
variables in any case, + - * / ( ), min(a, b, …), max(a, b, …), sqrt(a) and
if(x, a, b) = a when x > 0, else b. Added for money: round(a), floor(a), ceil(a).
A small parser instead of eval, so an equation can only do arithmetic.
"""

import math
import re

TOKEN = re.compile(r"\s*(?:(?P<num>\d+(?:\.\d*)?|\.\d+)|(?P<id>[A-Za-z_]\w*)|(?P<op>[-+*/(),]))", re.ASCII)
MAX_LENGTH = 500

# name -> (min args, max args, function of the arguments as lazy thunks)
FUNCTIONS = {
	"MIN": (1, None, lambda args: min(a() for a in args)),
	"MAX": (1, None, lambda args: max(a() for a in args)),
	"IF": (3, 3, lambda args: args[1]() if args[0]() > 0 else args[2]()),
	"SQRT": (1, 1, lambda args: math.sqrt(max(0, args[0]()))),
	"ROUND": (1, 1, lambda args: math.floor(args[0]() + 0.5)),
	"FLOOR": (1, 1, lambda args: math.floor(args[0]())),
	"CEIL": (1, 1, lambda args: math.ceil(args[0]())),
}


class FormulaError(ValueError):
	pass


def _tokenize(source):
	tokens, pos = [], 0
	source = source.rstrip()
	while pos < len(source):
		match = TOKEN.match(source, pos)
		if not match:
			raise FormulaError(f'Unexpected "{source[pos:].lstrip()[0]}"')
		if match["num"]:
			tokens.append(("num", float(match["num"])))
		elif match["id"]:
			tokens.append(("id", match["id"].upper()))
		else:
			tokens.append((match["op"], match["op"]))
		pos = match.end()
	return tokens


class _Parser:
	def __init__(self, source, names):
		self.tokens = _tokenize(source)
		self.names = names
		self.pos = 0

	def peek(self):
		return self.tokens[self.pos][0] if self.pos < len(self.tokens) else None

	def next(self):
		if self.pos >= len(self.tokens):
			raise FormulaError("Equation ends too early")
		self.pos += 1
		return self.tokens[self.pos - 1]

	def take(self, kind):
		if self.peek() != kind:
			raise FormulaError(f'Expected "{kind}"' if self.peek() else f'Missing "{kind}"')
		self.pos += 1

	def parse(self):
		root = self.expr()
		if self.pos < len(self.tokens):
			raise FormulaError(f'Unexpected "{self.tokens[self.pos][1]}"')
		return root

	def expr(self):
		node = self.term()
		while self.peek() in ("+", "-"):
			node = self.binary(self.next()[0], node, self.term())
		return node

	def term(self):
		node = self.unary()
		while self.peek() in ("*", "/"):
			node = self.binary(self.next()[0], node, self.unary())
		return node

	@staticmethod
	def binary(op, a, b):
		return {
			"+": lambda v: a(v) + b(v),
			"-": lambda v: a(v) - b(v),
			"*": lambda v: a(v) * b(v),
			"/": lambda v: a(v) / b(v),
		}[op]

	def unary(self):
		if self.peek() == "-":
			self.pos += 1
			node = self.unary()
			return lambda v: -node(v)
		if self.peek() == "+":
			self.pos += 1
			return self.unary()
		return self.primary()

	def primary(self):
		kind, value = self.next()
		if kind == "num":
			return lambda v: value
		if kind == "(":
			node = self.expr()
			self.take(")")
			return node
		if kind != "id":
			raise FormulaError(f'Unexpected "{value}"')
		if self.peek() == "(":
			return self.call(value)
		if value not in self.names:
			raise FormulaError(f'Unknown variable "{value}"')
		return lambda v: v[value]

	def call(self, name):
		if name not in FUNCTIONS:
			raise FormulaError(f'Unknown function "{name}"')
		low, high, function = FUNCTIONS[name]
		self.take("(")
		args = [self.expr()]
		while self.peek() == ",":
			self.pos += 1
			args.append(self.expr())
		self.take(")")
		if len(args) < low or (high and len(args) > high):
			raise FormulaError(f"{name.lower()}() takes {low} value{'s' if low > 1 else ''}")
		return lambda v: function([lambda a=a: a(v) for a in args])


def compile_formula(source, names):
	"""Returns evaluate(values) -> number; `values` is keyed by upper-case name.
	Raises FormulaError with a short message when the equation is not valid."""
	source = str(source or "")
	if not source.strip():
		raise FormulaError("Enter an equation")
	if len(source) > MAX_LENGTH:
		raise FormulaError(f"Equation is longer than {MAX_LENGTH} characters")
	root = _Parser(source, names).parse()

	def evaluate(values):
		try:
			result = float(root(values))
		except (ZeroDivisionError, OverflowError):
			raise FormulaError("gives no number (division by zero?)") from None
		if not math.isfinite(result):
			raise FormulaError("gives no number (division by zero?)")
		return result

	return evaluate
