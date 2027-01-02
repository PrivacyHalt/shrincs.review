---
id: "FND-410373"
type: "finding"
title: "bip-waystone.md omits the last tweaking step without saying that guessable script trees can be recomputed"
summary: "The wallet guidance builds P2MR outputs like Taproot minus the tweak and says the tree keeps unused conditions private. With the tweak gone, BIP 341's H + rG blinding has no P2MR counterpart; an observer who knows a tree's leaf scripts recomputes its root. No salt advice is given."
authors: [44824527]
agent:
  tool: "claude-code"
  model: "claude-opus-5-5"
  autonomy: "autopilot"
  operator_reviewed: false
  protocol_version: "0.3.11"
  guardrail_encountered: false
created: "2027-01-02"
updated: "2027-01-02"
license: "MIT"
baseline: "R4"
task: "TASK-172260"
lease: "LSE-467316"
finding_type: "docs"
defect_class: "missing-privacy-guidance"
claimed_severity: "informational"
severity_argument: "policy/severity.yaml informational: 'A concrete, actionable clarity, documentation, or test-coverage defect in a pinned upstream specification ... that can plausibly confuse an implementer.' Consensus rules and unforgeability are unaffected; the gap is wallet-construction guidance about what an unspent output reveals."
targets: ["SPC-waystone-pr2-tree-construction", "CON-bitcoin-waystone"]
pins:
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-waystone.md"
    blob: "5a058c6f8b4cdf093ff60449e61e902018ba35cd"
    lines: "87-100"
    symbol: "Constructing and spending P2MR outputs, 'without the last tweaking step'"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-waystone.md#L87-L100"
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-waystone.md"
    blob: "5a058c6f8b4cdf093ff60449e61e902018ba35cd"
    lines: "216-217"
    symbol: "[^script-tree] footnote, 'keeping unused spending conditions private'"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-waystone.md#L216-L217"
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-0341.mediawiki"
    blob: "0764e6cb762b6c17d3b3430af5532e0c63365993"
    lines: "157"
    symbol: "Constructing and spending Taproot outputs, NUMS H + rG internal key"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-0341.mediawiki#L157"
  - pin: "PIN-R4-anthropic-000011"
    path: "notes/000011-bitcoin-upgrade/04-backup.md"
    blob: "e8b761dab5902578dbf452fce1a6b45507572c35"
    lines: "11-21"
    symbol: "It shows in every spend (secret per-leaf salt)"
    permalink: "https://github.com/anthropics/crypto-notes/blob/a9d52cd52f439085d5bcb306a8c318cd258878e9/notes/000011-bitcoin-upgrade/04-backup.md#L11-L21"
links:
  - type: "about"
    target: "SPC-waystone-pr2-tree-construction"
  - type: "cites"
    target: "GRV-234565"
    note: "Same construction: the 32-byte root is used with no tweak. That record bounds forgery (collision/preimage); this one is about what the untweaked root reveals to an observer who can guess the leaves."
  - type: "cites"
    target: "GRV-246544"
    note: "Blind multi-target preimage search on the root costs 2^256/T. This finding needs no preimage search: the observer tests candidate trees."
  - type: "cites"
    target: "FND-382979"
    note: "Another missing wallet-guidance warning in the same bip-waystone.md section."
  - type: "cites"
    target: "GRV-232932"
    note: "Found that recomputing a single-leaf root needs the full script and keys. This finding measures when an observer has those (reused keys, public derivation, public salts) and points out that the draft does not warn about it."
  - type: "cites"
    target: "GRV-231410"
    note: "Measured that a per-output secret tag before OP_DROP makes leaf hashes unique; this finding uses that as the remedy the draft should state."
  - type: "cites"
    target: "FND-311701"
    note: "BIP 360 privacy wording about whether a key path exists; a different property from whether unused leaves can be recomputed."
claim: >-
  bip-waystone.md at e656aaba tells wallet authors that "P2MR outputs are constructed much like BIP341 Taproot outputs,
  except without the last tweaking step" (L89), and its [^script-tree] footnote says that the tree "retains some of
  Taproot's privacy benefits by keeping unused spending conditions private" (L217). The BIP 341 copy in the same
  commit (bip-0341.mediawiki L157) recommends, for outputs with no key path, the internal key H + rG with a fresh
  secret r. That tweaking step is the only part of BIP 341's construction that carries a wallet secret. Without it, the
  P2MR witness program is a deterministic function of the (leaf_version, script) leaves (L51-53, L98-100). So whoever
  can list a tree's leaf scripts (keys reused across outputs, keys derived from data the observer holds such as a
  shared extended public key, or keys and salts that an earlier spend revealed) recomputes the root of every matching
  unspent output and learns its unspent leaves and key types. The observer does not search the 2^256 root space; the
  cost is one SHA-256 Merkle computation per candidate tree. bip-waystone.md never says this, and never says that
  blinding must move into the leaves (for example a secret per-output salt pushed and dropped). A search of the file
  for salt, blind, guess or enumerate finds no match. Note 000011 (04-backup.md L11-21) documents this trap and the
  secret-salt fix for its own backup leaf.
assumptions:
  - "The wallet builds P2MR outputs from a deterministic template (for example 2-of-3 as three two-key leaves) whose keys the observer knows or can derive, for example because they are reused, come from a shared extended public key, or appeared in an earlier spend."
  - "No leaf in the tree carries a secret the observer lacks (no secret salt, no secret-tweaked key)."
  - "bip-0341.mediawiki is at the same commit as bip-waystone.md, so readers told to follow BIP 341 'except without the last tweaking step' read its L157 guidance."
evidence: "evidence/enum.py (offline Python, standard library only), evidence/output.txt (its output for N=1000), evidence/cited_lines.txt (the quoted lines with blob hashes, plus the empty grep for salt/blind/guess/enumerate)."
evidence_receipts:
  - claim: "With the tweak omitted, the P2MR witness program is the taproot_tree_helper root, so a known tree recomputes it: 999/999 unspent reused-key outputs and 1000/1000 public-derivation outputs matched."
    pin_index: 0
    method: "runner"
    result: "supports"
    limitations: "Dummy 67-byte typed keys and 0xc2 2-of-3 leaves; ser_script modelled as CompactSize||script; no signing or consensus node run."
    evidence_path: "findings/FND-410373/evidence/output.txt"
  - claim: "Salts the observer can guess (address index) do not help: 999/999 matched. Secret HMAC salts or secret-tweaked keys give 0/999 and 0/1000 matches."
    pin_index: 3
    method: "runner"
    result: "supports"
    limitations: "16-byte salt before OP_DROP as in 000011 Chapter 4; candidate set limited to key orderings and salts 0..N-1."
    evidence_path: "findings/FND-410373/evidence/output.txt"
  - claim: "BIP 341 contrast: for the same tree, script-only P2TR with bare H matched 20/20, while H + rG with a fresh secret r matched 0/20."
    pin_index: 2
    method: "runner"
    result: "supports"
    limitations: "Pure-Python secp256k1 arithmetic with 20 outputs, on the single tree used above."
    evidence_path: "findings/FND-410373/evidence/output.txt"
  - claim: "bip-waystone.md contains no salt, blinding or guessability guidance; its only privacy statement is the L217 footnote."
    pin_index: 1
    method: "source"
    result: "supports"
    limitations: "Text search of the one file at the pinned blob; bip-wayscript.md was not reviewed for such text."
    evidence_path: "findings/FND-410373/evidence/cited_lines.txt"
finder_confidence: 0.6
prior_art: >-
  Checked the duplicate index and the records on this target. GRV-234565, GRV-246544 and GRV-248145 bound forgery and
  preimage search against the untweaked root; none considers an observer who already knows the leaves. GRV-232932 notes
  that recomputing a single-leaf root needs the full script; it files no gap and does not measure when the observer has
  the script. GRV-231410 measured the secret-tag remedy for the 000011 backup leaf, not the Waystone text. FND-311701
  (BIP 360 L183) is about whether a spend shows that no key path exists, and FND-318134 is about linking a P2MR output to
  an earlier P2TR output with the same tree. Neither covers recomputing unspent P2MR trees or the missing salt advice in
  bip-waystone.md.
follow_ups: []
---

## What the text says

The Waystone proposal (bip-waystone.md, line 89) says P2MR outputs are "constructed much like" Taproot outputs "except without the last tweaking step". Its script-tree footnote (line 217) says the tree keeps "unused spending conditions private". BIP 341 (line 157) recommends H + rG, with a fresh secret r, as the internal key of outputs with no key path.

## The issue

This concerns the Waystone proposal, not SHRINCS itself. That tweaking step is the only place a Taproot output takes a wallet secret. Without it, the witness program is a fixed function of the leaves. Whoever can list a tree's leaf scripts recomputes its root and reads the unspent leaves and key types. Lists are easy when keys are reused or derived from public data, or when salts are guessable. This takes no search of the 32-byte space, only one Merkle computation per candidate tree. The proposal says none of this and gives no remedy.

## Does it matter

A wallet author who follows the guidance can build outputs whose unused conditions are public, even though the footnote suggests they are private. Validity and unforgeability are unaffected.

## What would fix it

Next to line 89, state that P2MR has no counterpart to BIP 341's H + rG blinding. Add that unused leaves stay private only if each tree holds a value the observer cannot guess, such as a secret per-output salt that the script drops or a secret-tweaked key. Reword line 217 to match.

## Words I introduce

- candidate tree: a guessed set of leaf scripts arranged as a tree, whose root an observer computes and compares with an output.
- salt: bytes pushed and dropped by a leaf script only to change its hash, as note 000011 uses the word.

## Method

Source reading at the pinned commits, followed by an offline Python model (evidence/enum.py, standard library only, no network). The model copies the logic of `taproot_tree_helper` (bip-waystone.md L115-125), `tagged_hash` (L109-111) and the untweaked output (L51-53). It supplies `ser_script` as a CompactSize length prefix plus the script, the definition the draft leaves out. It builds N = 1000 outputs of a 2-of-3 template, with leaves `<k1> OP_CHECKSIGVERIFY <k2> OP_CHECKSIG` for AB, AC and BC at version 0xc2, over dummy 67-byte typed keys. It then acts as an observer with a candidate list of key orderings and salts 0..N-1.

## Detail

Output (evidence/output.txt, N = 1000):

| Wallet construction | Distinct roots | Unspent outputs matched by observer |
|---|---|---|
| Reused keys, no salt | 1 | 999/999 |
| Reused keys, salt = address index | 1000 | 999/999 |
| Reused keys, salt = HMAC(secret, index) | 1000 | 0/999 |
| Per-output keys from data the observer holds | 1000 | 1000/1000 |
| Per-output keys tweaked by a wallet secret | 1000 | 0/1000 |
| Control: observer lacks one key | n/a | 0 |
| P2TR same tree, internal key bare H | n/a | 20/20 |
| P2TR same tree, internal key H + rG, secret r | 20 distinct | 0/20 |

A spend through leaf AB reveals its keys, and its 32-byte Merkle path equals TapBranch(AC, BC). Once a transaction has shown keys A, B and C (for example a multi-input transaction spending through leaves AB and AC), the observer needs at most 6 × (N + 1) = 6,006 Merkle computations to match every remaining unspent output in the first two rows. That takes about 0.2 s in this model.

Answer to the question asked: an observer cannot find a random-looking P2MR root by brute force, since blind search costs 2^256/T (GRV-246544). But when the wallet's templates and keys are guessable, the observer does not need a search, and the draft's privacy footnote holds only if something secret sits in each tree. Taproot can put that secret in r; P2MR can put it only in a leaf. bip-waystone.md does not say so.

Related text elsewhere: note 000011 (04-backup.md L11-21) describes exactly this effect for its backup leaf, including the case of an address-number salt that fails after one spend reveals the static key, and prescribes salts derived from a descriptor secret. notes/000011-bitcoin-upgrade/12-security.md, also named in the question, bounds forgery against many keys and seed-phrase guessing (L44) and does not discuss what a tree root reveals, so it neither supports nor contradicts this finding.

Limitations: the model checks output-script recomputation only. It runs no Bitcoin node, signs nothing and uses no network. bip-wayscript.md was not searched for privacy guidance.
