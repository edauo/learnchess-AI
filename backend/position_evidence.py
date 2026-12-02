"""Request-scoped evidence. Every engine line keeps its own legal starting position."""
from .chess_analysis import color_name, line_facts, move_line, notation
from .response_validator import validated_line


class PositionEvidence:
    def __init__(self):
        self.rows = {}

    def add(self, kind, **row):
        key = f"e{len(self.rows) + 1}"
        self.rows[key] = {"kind": kind, **row}
        return key

    def line(self, board, moves, kind, **data):
        moves = moves[:6]
        line = move_line(board, moves)
        return self.add(kind, fen=board.fen(), side_to_move=color_name(board.turn),
                 line=line, san=notation(line), events=line_facts(board, moves), **data)

    def engine(self, board, result, roots, label, *, rank=1, hypothesis=None):
        moves = validated_line(board, result)
        return self.line(board, moves, "engine", scope=("candidates" if roots else "all_legal_moves"),
                  roots=[move.uci() for move in roots or ()], depth=result["depth"],
                  score_white=result["score"], score_statement=label, rank=rank, hypothesis=hypothesis)

    def observations(self, texts):
        for text in dict.fromkeys(texts):
            if text:
                self.add("observation", text=text)
