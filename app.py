"""A small calculator web server using only the Python standard library."""

import ast
import json
import math
import operator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
             ast.Div: operator.truediv, ast.Mod: operator.mod}


def calculate(expression):
    if not isinstance(expression, str) or not expression.strip() or len(expression) > 200:
        raise ValueError("Enter an expression of up to 200 characters.")
    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise ValueError("Invalid expression.") from exc

    def evaluate(node, depth=0):
        if depth > 50:
            raise ValueError("Expression is too complex.")
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = node.value
        elif isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            value = OPERATORS[type(node.op)](evaluate(node.left, depth + 1), evaluate(node.right, depth + 1))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand, depth + 1)
            value = value if isinstance(node.op, ast.UAdd) else -value
        else:
            raise ValueError("Only numbers and basic arithmetic are supported.")
        if abs(value) > 1e100 or not math.isfinite(value):
            raise ValueError("Result is too large.")
        return value

    try:
        result = evaluate(tree.body)
    except ZeroDivisionError as exc:
        raise ValueError("Cannot divide by zero.") from exc
    except (OverflowError, RecursionError) as exc:
        raise ValueError("Expression is too complex.") from exc
    return int(result) if isinstance(result, float) and result.is_integer() else result


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        body = (ROOT / "index.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/calculate":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 4096:
                raise ValueError("Invalid request size.")
            data = json.loads(self.rfile.read(length))
            result = calculate(data.get("expression"))
            payload, status = {"result": result}, 200
        except (ValueError, TypeError, AttributeError, UnicodeDecodeError) as exc:
            payload, status = {"error": str(exc) or "Invalid request."}, 400
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("Calculator running at http://127.0.0.1:8000 (press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
