'use strict';

// Seat-verified: `node --test scripts/witness-decide.test.js` (Node ≥ 20). No network, no I/O.
// Pins the three rules of scripts/witness-decide.js and the UNCHANGED verdict semantics.
const test = require('node:test');
const assert = require('node:assert/strict');
const { TOKEN_RE, parseWitnessActors, decide } = require('./witness-decide.js');

const PR_AUTHOR = 'alice';
const TOKEN = 'EXTERNAL_WITNESS: SEAL';
const AUTHORIZED = 'ariffazil, Hermes-ASI';
// The author does everything the OLD gate used to accept: label + body token.
const PR = {
  user: { login: PR_AUTHOR },
  body: `lgtm\n\n${TOKEN}`,
  labels: [{ name: 'external-witness-attested' }],
};
const comment = (login, body = TOKEN) => ({ user: { login }, body });
const run = (comments, witnessActors = AUTHORIZED, pr = PR) =>
  decide({ pr, comments, witnessActors });

test('no comments ⇒ no-attestation (label + body token by the author are ignored)', () => {
  const d = run([]);
  assert.equal(d.ok, false);
  assert.equal(d.reason, 'no-attestation');
  assert.equal(d.witness, null);
  assert.deepEqual(d.attested, []);
});

test("the author's own attestation comment is rejected (author-only)", () => {
  const d = run([comment(PR_AUTHOR), comment('ALICE', 'external_witness: HOLD')]);
  assert.equal(d.ok, false);
  assert.equal(d.reason, 'author-only');
  assert.equal(d.attested.length, 2);
  assert.ok(d.attested.every((a) => a.isAuthor));
});

test('an authorized non-author comment passes; login compare is case-insensitive', () => {
  const d = run([comment('ArifFazil')]);
  assert.equal(d.ok, true);
  assert.equal(d.reason, 'authorized-comment');
  assert.equal(d.witness.login, 'ariffazil');
  assert.equal(d.witness.verdict, 'SEAL');
});

test('a non-author who is not in WITNESS_ACTORS is rejected', () => {
  const d = run([comment('mallory')]);
  assert.equal(d.ok, false);
  assert.equal(d.reason, 'witness-not-authorized');
  assert.equal(d.attested[0].authorized, false);
});

test('WITNESS_ACTORS unset, empty or blank ⇒ nobody can witness (fail-closed)', () => {
  for (const v of [undefined, null, '', '   ,  ,']) {
    // decide() directly — the run() helper's default parameter would stand in for `undefined`.
    const d = decide({ pr: PR, comments: [comment('ariffazil')], witnessActors: v });
    assert.equal(d.ok, false, `witnessActors=${JSON.stringify(v)}`);
    assert.equal(d.reason, 'witness-not-authorized');
    assert.deepEqual(d.authorized, []);
  }
});

test('author-only + unauthorized stranger ⇒ no valid witness', () => {
  const d = run([comment(PR_AUTHOR), comment('mallory')]);
  assert.equal(d.ok, false);
  assert.equal(d.reason, 'witness-not-authorized');
});

test('first valid witness wins among many comments, beyond one API page (>30)', () => {
  const comments = Array.from({ length: 75 }, (_, i) =>
    i === 60 ? comment('hermes-asi', 'EXTERNAL_WITNESS: APPROVE') : comment('mallory', 'noise'),
  );
  const d = run(comments);
  assert.equal(d.ok, true);
  assert.equal(d.witness.login, 'hermes-asi');
  assert.equal(d.witness.verdict, 'APPROVE');
  assert.equal(d.attested.length, 1);
});

test('verdict surfaced, case-insensitive; HOLD still satisfies presence (unchanged semantics)', () => {
  const d = run([comment('ariffazil', 'external_witness: hold')]);
  assert.equal(d.ok, true);
  assert.equal(d.witness.verdict, 'HOLD');
});

test('an authorized comment WITHOUT a valid token is not an attestation', () => {
  const d = run([comment('ariffazil', 'lgtm'), comment('ariffazil', 'EXTERNAL_WITNESS: maybe')]);
  assert.equal(d.ok, false);
  assert.equal(d.reason, 'no-attestation');
});

test('comments with null body or missing user are skipped', () => {
  const d = run([{ user: { login: 'ariffazil' }, body: null }, { body: TOKEN }]);
  assert.equal(d.ok, false);
  assert.equal(d.reason, 'no-attestation');
});

test('missing PR author: no self-collision, authorization still required', () => {
  assert.equal(decide({ pr: {}, comments: [comment('mallory')], witnessActors: AUTHORIZED }).ok, false);
  assert.equal(decide({ pr: {}, comments: [comment('ariffazil')], witnessActors: AUTHORIZED }).ok, true);
  assert.equal(decide({ comments: [comment('ariffazil')], witnessActors: AUTHORIZED }).ok, true);
});

test('a pre-parsed Set is accepted as the witness set', () => {
  const d = decide({ pr: PR, comments: [comment('ariffazil')], witnessActors: new Set(['ArifFazil']) });
  assert.equal(d.ok, true);
});

test('parseWitnessActors: trims, lowercases, drops empties; non-strings ⇒ empty', () => {
  assert.deepEqual(parseWitnessActors(' ArifFazil , , bob  '), new Set(['ariffazil', 'bob']));
  assert.deepEqual(parseWitnessActors(''), new Set());
  assert.deepEqual(parseWitnessActors(42), new Set());
});

test('TOKEN_RE requires a verdict word after the token (historical pattern kept)', () => {
  assert.ok(TOKEN_RE.test('EXTERNAL_WITNESS: SEAL'));
  assert.ok(TOKEN_RE.test('external_witness:approve'));
  assert.ok(!TOKEN_RE.test('EXTERNAL_WITNESS: maybe'));
  assert.ok(!TOKEN_RE.test('witness'));
});
