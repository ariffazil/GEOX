'use strict';

/**
 * W³ external-witness decision — pure function, no I/O, no GitHub client.
 *
 * FORGED 2026-12-28 (GEOX P0 follow-on, C4/C5). Why this exists: the external-witness
 * workflow used to accept three attestation paths that the PR AUTHOR controls — a label,
 * the PR body, and a comment from anyone at all (the author included). A witness gate that
 * trusts text controlled by the reviewed subject is not an independent witness.
 *
 * An attestation counts ONLY if all three hold:
 *   1. it is a COMMENT carrying the witness token (labels and the PR body are ignored);
 *   2. the comment author is NOT the PR author;
 *   3. the comment author is in the authorized witness set — the WITNESS_ACTORS repository
 *      variable, comma-separated logins. Unset or empty ⇒ nobody is authorized (fail-closed).
 *
 * Verdict semantics are UNCHANGED: any attestation comment satisfies the PRESENCE check;
 * the verdict word is surfaced for the audit receipt, not acted on here.
 *
 * Consumed by .github/workflows/external-witness.yml via actions/github-script, which
 * checks this module out from the PR's BASE branch — never from the PR under review.
 * Verified on the seat by `node --test scripts/witness-decide.test.js`.
 */

// Presence token. Identical to the pre-2026-12-28 workflow pattern (case-insensitive).
const TOKEN_RE = /EXTERNAL_WITNESS:\s*(SEAL|HOLD|APPROVE)/i;

/** Comma-separated logins → lowercase Set. Anything that is not a string ⇒ empty Set. */
function parseWitnessActors(raw) {
  if (typeof raw !== 'string') return new Set();
  return new Set(
    raw
      .split(',')
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean),
  );
}

function loginOf(x) {
  const login = x && x.user && x.user.login;
  return typeof login === 'string' ? login.toLowerCase() : '';
}

/**
 * @param {object} p
 * @param {{user?: {login?: string}}} p.pr          the pull request payload
 * @param {Array<{user?: {login?: string}, body?: string|null}>} p.comments  issue comments, all pages
 * @param {string|Set<string>} p.witnessActors      raw WITNESS_ACTORS value, or a pre-parsed Set
 * @returns {{ok: boolean, reason: string,
 *            witness: null | {login: string, verdict: string},
 *            attested: Array<{login: string, verdict: string, isAuthor: boolean, authorized: boolean}>,
 *            authorized: string[]}}
 */
function decide({ pr, comments, witnessActors } = {}) {
  const author = loginOf(pr);
  const allowed =
    witnessActors instanceof Set
      ? new Set([...witnessActors].map((s) => String(s).toLowerCase()))
      : parseWitnessActors(witnessActors);
  const attested = [];
  for (const c of Array.isArray(comments) ? comments : []) {
    const body = c && c.body;
    const login = loginOf(c);
    if (typeof body !== 'string' || !login) continue;
    const m = body.match(TOKEN_RE);
    if (!m) continue;
    attested.push({
      login,
      verdict: m[1].toUpperCase(),
      isAuthor: login === author,
      authorized: allowed.has(login),
    });
  }
  const witness = attested.find((a) => !a.isAuthor && a.authorized) || null;
  const base = { witness, attested, authorized: [...allowed] };
  if (witness) return { ok: true, reason: 'authorized-comment', ...base };
  if (attested.length === 0) return { ok: false, reason: 'no-attestation', ...base };
  if (attested.every((a) => a.isAuthor)) return { ok: false, reason: 'author-only', ...base };
  return { ok: false, reason: 'witness-not-authorized', ...base };
}

module.exports = { TOKEN_RE, parseWitnessActors, decide };
