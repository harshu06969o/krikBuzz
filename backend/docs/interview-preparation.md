# Why lock the match?

A rollback must undo both the ball and its number. Incrementing the locked match head in the same transaction achieves that. A separate global sequence would leave holes and mix matches.
