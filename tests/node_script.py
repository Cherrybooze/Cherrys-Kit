"""Page scripts under test run in node through here.

Node ends without a word, and without an error, once everything a script still waits for can never come. A test whose
checks stand behind such a wait would pass without them; to_the_end() makes its script fail instead.
"""
import re

CHECK = "\nprocess.on('exit', code => { if (!code && !globalThis.cameToItsEnd) { console.error('The test never came to its end'); process.exitCode = 1; } });\n"


def to_the_end(source):
    """The script, with a check that its last async part, (async () => { ... })().catch(...), came to its end."""
    # Some end the process themselves, right after their last check
    source = source.replace('process.exit(0)', '(globalThis.cameToItsEnd = true, process.exit(0))')
    found = list(re.finditer(r'\}\)\(\)(?=\s*\.catch\()', source))
    if not found:
        return source
    last = found[-1]
    return source[:last.start()] + '})().then(() => { globalThis.cameToItsEnd = true; })' + source[last.end():] + CHECK
