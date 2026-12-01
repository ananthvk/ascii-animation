"""Regression checks for keyed random streams."""

from ascii_animation import Context, RandomSource


def test_streams_are_reproducible_and_order_independent() -> None:
    """A second subsystem or a repeated view cannot advance another stream."""
    source = Context(10, 10, seed=7).random
    first = source.stream("sparks", 3).random()
    source.numpy("dust", 4).random(10)
    assert source.stream("sparks", 3).random() == first
    assert source.seed_for("spark", 3) != source.seed_for("spark", "3")
    assert source.seed_for("a", "bc") != source.seed_for("ab", "c")
    assert source.branch("lantern") != RandomSource(source.seed)
    assert source.numpy("stars").integers(1000, size=5).tolist() == (
        RandomSource(7).numpy("stars").integers(1000, size=5).tolist()
    )
