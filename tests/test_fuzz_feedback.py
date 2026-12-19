"""Feedback scrubbing (`aicad.feedback.scrub`): pure properties (run under the `ci` and `fuzz` Hypothesis profiles,
`--hypothesis-profile=fuzz` for the long run).

- A private value planted anywhere in ordinary text never survives the scrub: the project and home paths, the user's
  and the machine's names, an email, a token.
- Scrubbing is idempotent: scrubbed text scrubs to itself."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.feedback import Scrubber, scrub

words = st.lists(st.sampled_from(["the", "box", "fails", "N/mm", "parts/a.py", "3.2", "mm", "`build`", "and/or",
                                  "(see", "it)", "0.1.0", "OCCT-082", "\n", "##", "x:", "a,b"]), max_size=12)
names = st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=4, max_size=10).filter(
    lambda n: n not in {"user", "users", "root", "admin", "home", "test", "build", "runner", "ubuntu", "local",
                        "laptop", "server", "default", "guest", "aicad", "parts", "project", "desktop", "macbook",
                        "fails"})


@st.composite
def planted(draw):
    user, host = draw(names), draw(names)
    if user == host:
        host += "x"
    scrubber = Scrubber(root=f"/home/{user}/work/proj", home=f"/home/{user}", names={user: "user", host: "host"})
    secrets = [f"/home/{user}/work/proj/parts/a.py", f"/home/{user}/notes.txt", user, host,
               f"{user}@example.org", "ghp_" + "a1B2" * 6]
    secret = draw(st.sampled_from(secrets))
    before, after = draw(words), draw(words)
    text = " ".join([*before, secret, *after])
    return scrubber, text, user, host


@given(planted())
def test_planted_private_values_never_survive(case):
    scrubber, text, user, host = case
    out = scrub(text, scrubber).text
    assert user not in out and host not in out and "ghp_" not in out


@given(planted())
def test_scrub_is_idempotent(case):
    scrubber, text, _, _ = case
    once = scrub(text, scrubber).text
    assert scrub(once, scrubber).text == once
