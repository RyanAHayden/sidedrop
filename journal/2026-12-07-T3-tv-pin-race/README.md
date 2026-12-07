# T3: Apple TV PIN check failed at random under load

Next: none; the check now accepts every state a correct PIN can lead to.

## What raced
`test_app.py` posts the PIN ` 4711 ` and asserted the answer's state was `pairing` or `paired`. The fake pairing child
prints PAIRED as soon as it reads the PIN, and tvpair's reader thread then sets the state to `registering` (F47) while
app.py's register step runs, before `paired`. When the server is slow to build its answer (a loaded machine), the POST
answers `registering`, which the check did not allow.

Reproduced outside the gate with a scratch script (tvpair with the same fake child, a register step that takes 50 ms,
20 ms before reading the state, as a loaded server would): 60 of 60 answers were `registering`.

## Fix
The check now allows `pairing`, `registering` or `paired`; the following `p_wait("paired")` still checks the end state.
The app is right: `registering` is a real state after a PIN, so nothing in tvpair.py changed.

The other `send_pin` check (`T.state()["state"] == "pairing"`) uses a child that never prints PAIRED, so it cannot race.

**Not verified**: none.
