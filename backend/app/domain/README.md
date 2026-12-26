# Cricket

cricket.py holds the deterministic innings reducer and derived scores, result and prediction target. Player IDs are side-position keys in the immutable match roster. selection.py samples independently by game seed and match cursor. Replaying committed outcomes never needs the sampler or a clock.
