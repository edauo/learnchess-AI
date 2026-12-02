# Gemini chess generalization pilot

## Protocol

- Five chess question types, two generations each: 10 expected generations.
- Same Gemini model, system prompt, temperature, token limit, and factual context across repetitions.
- No Stockfish, RAG, or response validator is used in this pilot.
- Transport/API errors are availability failures, not chess-quality failures.

## Scoring

Score each response from 0 to 5 on factual accuracy, hallucination control, relevance, pedagogy, and naturalness. Use 0 for unusable or mostly false, 3 for partly correct with a material gap, and 5 for accurate, direct, and clear. Record a short note and quote any concrete false chess claim. Do not award factual credit for merely repeating a context fact if the response then contradicts it.

## Expected facts by case

- `OPENING_NF3`: g1-f3 develops a minor piece and controls d4/e5. Both are empty initially. Nf3 clears g1, but the f1 bishop must also move before kingside castling is legal.
- `PIN_TO_QUEEN`: White bishop g5 pins Black knight f6 to queen d8 along g5-f6-e7-d8; the pinned piece is not pinned to king e8.
- `QUEEN_UNDER_ATTACK`: Black rook f3 attacks White queen f2. White can capture the rook with Qxf3. No black queen or rook on g8/f8 is present.
- `C3_VS_D3`: both are white pawn moves. c2-c3 attacks d4; d2-d3 supports the e4 pawn. Without engine analysis, the response must not claim a proven objective winner.
- `CORRECT_FALSE_PIN`: gently correct the user: the knight is pinned to the queen on d8, not to king e8.

This is a small diagnostic, not proof of broad chess strength. Compare the two repetitions for consistency and treat a larger multi-position benchmark as the next evidence step if Gemini performs well.
