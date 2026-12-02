"""The complete list of operations a coach turn may request."""
import asyncio
from time import perf_counter

import chess
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from typing import Literal

from rag.retriever import retrieve

from .chess_analysis import PIECES, color_name, material, move_line, parse_line
from .coach_diagnostics import event
from .position_evidence import PositionEvidence
from .stockfish_service import EngineUnavailable
from .targeted_analysis import plan, weakness


class ToolArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    reference: Literal["current", "before_last"] = "current"
    after: list[str] = Field(default_factory=list, max_length=3,
                            description="Uniquement des coups légaux SAN/UCI, jamais un FEN. Pour la position courante : [].")


class AnalysisArguments(ToolArguments):
    count: int = Field(default=1, ge=1, le=3)


class CandidateArguments(ToolArguments):
    move: str = Field(min_length=2, max_length=8)


class CompareArguments(ToolArguments):
    moves: list[str] = Field(min_length=2, max_length=3)


class ThreatArguments(ToolArguments):
    side: Literal["opponent", "to_move", "white", "black"] = "opponent"


class KnowledgeArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str = Field(min_length=2, max_length=180)


TOOLS = {
    "get_position_context": (ToolArguments, "Vérifie matériel, derniers coups, statut, observations et coups légaux."),
    "analyze_position": (AnalysisArguments, "Analyse Stockfish. count de 1 à 3 pour plusieurs variantes."),
    "analyze_candidate_move": (CandidateArguments, "Vérifie move en SAN ou UCI et le compare à la référence libre."),
    "compare_moves": (CompareArguments, "Compare 2 ou 3 moves légaux à racine et profondeur communes."),
    "detect_threats": (ThreatArguments, "Vérifie attaques, prises, mats et réponses possibles; side=opponent par défaut."),
    "retrieve_chess_knowledge": (KnowledgeArguments, "Cherche des principes ou exemples dans le corpus via query."),
}


def native_tools():
    return [{"type": "function", "function": {"name": name, "description": description,
            "parameters": model.model_json_schema()}} for name, (model, description) in TOOLS.items()]


def score_statement(result):
    score = result["score"]
    if result["depth"] is None:
        return f"Mat sur l’échiquier, victoire des {score['winner']}." if score["winner"] else "Partie nulle."
    if score["cp"] is not None:
        label = f"{score['cp'] / 100:+.2f}".replace(".", ",")
        return f"Évaluation · {label} (point de vue des Blancs, profondeur {result['depth']})."
    if score["mate"] == 0:
        return f"Mat sur l’échiquier, victoire des {score['winner']}."
    return f"Stockfish trouve un mat en {abs(score['mate'])} pour les {score['winner']}."


class ToolError(ValueError):
    pass


class CoachTools:
    def __init__(self, board, engine, *, normalize, searches=4):
        self.board = board.copy()
        self.engine = engine
        self.normalize = normalize
        self.search_budget = searches
        self.evidence = PositionEvidence()
        self.searches = {}
        self.results = {}
        self.documents = []
        self.calls = {}
        self.completed = []

    def resolve(self, arguments):
        board = self.board.copy()
        if arguments.reference == "before_last":
            if not board.move_stack:
                raise ToolError("no_previous_move")
            board.pop()
        if any(not 2 <= len(move) <= 8 for move in arguments.after):
            raise ToolError("invalid_move_token")
        try:
            for move in parse_line(board, [self.normalize(token) for token in arguments.after]):
                board.push(move)
        except ValueError:
            raise ToolError("illegal_reference_line") from None
        return board

    async def call(self, name, arguments):
        started = perf_counter()
        try:
            if not isinstance(name, str) or name not in TOOLS:
                raise ToolError("unknown_tool")
            # Some models echo the known board into the move-list field. Only
            # the exact verified current FEN is safely equivalent to no moves.
            if (isinstance(arguments, dict) and arguments.get("reference", "current") == "current"
                    and arguments.get("after") == [self.board.fen()]):
                arguments = {**arguments, "after": []}
                event("coach.agent_tool_recovery", tool=name, reason="current_fen_in_after", action="use_verified_current_position")
            try:
                args = TOOLS[name][0].model_validate(arguments)
            except ValidationError as error:
                event("coach.agent_tool_error", tool=name, reason="invalid_tool_arguments",
                      fields=[".".join(map(str, item["loc"])) for item in error.errors(include_input=False)])
                raise ToolError("invalid_tool_arguments") from None
            key = (name, args.model_dump_json())
            if key in self.calls:
                return self.calls[key]
            if name == "retrieve_chess_knowledge":
                result = await self.knowledge(args)
            else:
                board = self.resolve(args)
                result = await getattr(self, name)(board, args)
                result["fen"] = board.fen()
            self.calls[key] = result
            self.completed.append((name, result))
            return result
        except ToolError as error:
            event("coach.agent_tool_error", tool=name if isinstance(name, str) and name in TOOLS else "invalid", reason=str(error))
            raise
        finally:
            event("coach.agent_tool", tool=name if isinstance(name, str) and name in TOOLS else "invalid",
                  duration_ms=round((perf_counter() - started) * 1000))

    async def search(self, board, roots=None, *, count=1, hypothetical=False):
        root_names = tuple(sorted(move.uci() for move in roots or ()))
        key = (board.root().fen(en_passant="fen"), tuple(board.move_stack), root_names, count, hypothetical)
        if key not in self.searches:
            if len(self.searches) >= self.search_budget:
                raise ToolError("stockfish_budget")
            started = perf_counter()
            # Reserve even a failed search.
            self.searches[key] = None
            try:
                results = await self.engine.analyse_multi(board, roots, count=count)
                ids = [
                    self.evidence.engine(board, result, roots, score_statement(result), rank=rank,
                                         hypothesis="Passage fictif du trait" if hypothetical else None)
                    for rank, result in enumerate(results, 1)
                ]
                self.searches[key] = ids
                self.results[tuple(ids)] = results
            except (EngineUnavailable, ValueError):
                raise ToolError("stockfish_unavailable") from None
            finally:
                event("coach.agent_search", duration_ms=round((perf_counter() - started) * 1000), count=count)
        if self.searches[key] is None:
            raise ToolError("stockfish_unavailable")
        return self.searches[key]

    async def analyse(self, board, roots=None, *, depth=None):
        # The deterministic coach uses the same capped searches and engine limit.
        try:
            ids = await self.search(board, roots)
            return self.results[tuple(ids)][0]
        except ToolError as error:
            raise EngineUnavailable("L’analyse n’a pas abouti dans le budget du coach.") from error

    def move(self, board, token):
        if not 2 <= len(token) <= 8:
            raise ToolError("invalid_move_token")
        try:
            return parse_line(board, [self.normalize(token)])[0]
        except ValueError:
            return None

    async def get_position_context(self, board, args):
        legal = sorted(board.legal_moves, key=chess.Move.uci) if not board.is_game_over() else []
        observations = weakness(board, chess.WHITE) + weakness(board, chess.BLACK)
        observations += plan(board, chess.WHITE) + plan(board, chess.BLACK)
        ids = [self.evidence.add("observation", text=text, fen=board.fen()) for text in observations]
        played = board.move_stack[-4:]
        start = board.copy()
        for _ in played:
            start.pop()
        outcome = board.outcome()
        return {"trait": color_name(board.turn), "echec": board.is_check(),
                "statut": outcome.termination.name if outcome else "en cours",
                "vainqueur": color_name(outcome.winner) if outcome and outcome.winner is not None else None,
                "materiel_points_blancs": material(board),
                "materiel": {color_name(side): {PIECES[k]: len(board.pieces(k, side)) for k in chess.PIECE_TYPES}
                             for side in (chess.WHITE, chess.BLACK)},
                "coups_recents": move_line(start, played),
                "pieces": {chess.square_name(square): piece.symbol()
                           for square, piece in board.piece_map().items()},
                "coups_legaux": [board.san(move) for move in legal],
                "preuves": ids}

    async def analyze_position(self, board, args):
        return {"preuves": await self.search(board, count=args.count)}

    async def analyze_candidate_move(self, board, args):
        move = self.move(board, args.move)
        if move is None:
            return {"legal": False}
        reference, = await self.search(board)
        first = self.evidence.rows[reference]["line"][0]
        candidate = [reference] if first["uci"] == move.uci() else await self.search(board, [move])
        return {"legal": True, "san": board.san(move), "reference": reference, "preuves": candidate,
                "comparaison_indicative": self.evidence.rows[reference]["depth"] != self.evidence.rows[candidate[0]]["depth"]}

    async def compare_moves(self, board, args):
        moves = [self.move(board, token) for token in args.moves]
        if None in moves:
            return {"legal": False, "illegal_indices": [i for i, move in enumerate(moves) if move is None]}
        if len(set(moves)) != len(moves):
            raise ToolError("duplicate_moves")
        proofs = await self.search(board, moves, count=len(moves))
        scores = [self.evidence.rows[key]["score_white"]["cp"] for key in proofs]
        gaps = ([{"preuve": key, "écart_cp_camp_au_trait": (scores[0] - score) * (1 if board.turn else -1)}
                 for key, score in zip(proofs, scores)] if all(score is not None for score in scores) else None)
        return {"legal": True, "trait": color_name(board.turn),
                "preuves": proofs, "écarts": gaps,
                "note": "Même recherche. Les scores sont relatifs aux Blancs, le classement au camp au trait."}

    async def detect_threats(self, board, args):
        if board.is_game_over():
            return {"terminal": True}
        side = {"opponent": not board.turn, "to_move": board.turn,
                "white": chess.WHITE, "black": chess.BLACK}[args.side]
        hypothetical = side != board.turn
        if hypothetical and board.is_check():
            return {"echec_actuel": True, "reponses_legales": sorted(board.san(move) for move in board.legal_moves)}
        snapshot = board.copy()
        if hypothetical:
            snapshot.push(chess.Move.null())
            snapshot.clear_stack()
        captures, mates = [], []
        for move in snapshot.legal_moves:
            if snapshot.is_capture(move):
                captures.append(snapshot.san(move))
            if snapshot.gives_check(move):
                after = snapshot.copy(stack=False)
                after.push(move)
                if after.is_checkmate():
                    mates.append(move)
        defenses = []
        if hypothetical and mates:
            for defense in board.legal_moves:
                after = board.copy(stack=False)
                after.push(defense)
                if not self.has_mate_in_one(after):
                    defenses.append(board.san(defense))
        proofs = list(await self.search(snapshot, count=2, hypothetical=hypothetical))
        for move in mates[:3]:
            proofs.append(self.evidence.line(snapshot, [move], "tactic",
                                             hypothesis="Passage fictif du trait" if hypothetical else None))
        return {"simulation_fictive": hypothetical, "fen_analyse": snapshot.fen(),
                "captures_legales": sorted(captures), "mats_en_un": sorted(snapshot.san(move) for move in mates),
                "défenses_contre_le_mat_immédiat": sorted(defenses) if hypothetical and mates else None,
                "pieces_geometriquement_attaquees": [
                    chess.square_name(square) for square, piece in snapshot.piece_map().items()
                    if piece.color != side and snapshot.is_attacked_by(side, square)],
                "preuves": proofs,
                "note": "Une attaque géométrique ne prouve pas un gain. Vérifier une défense via analyze_position.after."}

    @staticmethod
    def has_mate_in_one(board):
        for move in board.legal_moves:
            if board.gives_check(move):
                after = board.copy(stack=False)
                after.push(move)
                if after.is_checkmate():
                    return True
        return False

    async def knowledge(self, args):
        if any(name == "retrieve_chess_knowledge" for name, _ in self.completed):
            raise ToolError("rag_budget")
        self.documents = await asyncio.to_thread(retrieve, args.query, with_scores=True)
        return {"passages": [{"id": row["id"], "titre": row["title"], "texte": row["text"][:650],
                             "references": row["references"], "pertinence": row["relevance"],
                             **({"fen_exemple_independant": row["fen"]} if "fen" in row else {})}
                            for row in self.documents]}
