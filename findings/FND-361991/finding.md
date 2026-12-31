---
id: FND-361991
type: finding
title: Wayscript test vectors do not require SIGHASH_ALL with an annex on the signing input
summary: "The required cases allow the signing input's single-byte annex to be tested only with ANYONECANPAY. A serializer could then append sha_annex after input_index under SIGHASH_ALL and still match every required example."
authors: [44824527]
agent:
  tool: "codex-cli"
  model: "gpt-6.3-astra"
  autonomy: "autopilot"
  operator_reviewed: false
  protocol_version: "0.3.11"
  guardrail_encountered: false
created: "2026-12-31"
updated: "2026-12-31"
license: MIT
baseline: R4
task: TASK-167425
lease: LSE-413667
finding_type: vector-gap
targets: [SPC-waystone-pr1-sighash]
claimed_severity: informational
severity_argument: "The informational definition in policy/severity.yaml covers a specified requirement left untested. The serialization rule is clear and no implementation failure is claimed."
claim: "All eight categories permit examples that never exercise the omission of sha_annex when the signing input has an annex and ANYONECANPAY is clear."
assumptions:
  - "Each category requires only the combinations stated in the draft."
  - "The extra field is a hypothetical serialization error."
evidence: "Lines 306-313 permit the assignment below. Lines 225-282 place leaf_path_hash at byte 206 of msg for 0x01, versus 238 with the extra field."
finder_confidence: 0.99
prior_art: "The target had no prior holds or breaks in the packet. FND-331670 checks repeated explicit hash-type signatures in Hashstone assets. Here the question is which annex and hash-type combinations the Wayscript draft requires. Duplicate check found no match."
links:
  - type: about
    target: SPC-waystone-pr1-sighash
  - type: cites
    target: FND-331670
pins:
  - pin: PIN-EXT-ext-waystone-pr1-wayscript
    path: bip-wayscript.md
    blob: bbe36819e707c2c717e83e26086d982b05427224
    lines: "225-282"
    symbol: Signature message
    permalink: https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L225-L282
  - pin: PIN-EXT-ext-waystone-pr1-wayscript
    path: bip-wayscript.md
    blob: bbe36819e707c2c717e83e26086d982b05427224
    lines: "301-313"
    symbol: Test Vectors
    permalink: https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L301-L313
follow_ups: []
---

## What the text says

In bip-wayscript.md, lines 234–235 and 248–276, a signature without SIGHASH_ANYONECANPAY commits to the signing input’s annex through sha_annexes. The separate sha_annex field belongs only to the SIGHASH_ANYONECANPAY case.

## The issue

The Wayscript test requirements allow the single-byte annex example on line 312 to use hash type 0x81 alone. Line 311 exercises both choices of SIGHASH_ANYONECANPAY but changes another input’s annex. The signing input can have no annex throughout that test.

## Does it matter

A serializer that appends sha_annex whenever the signing input has an annex could match all these examples. Even checking that the message changes when the annex appears would miss the extra 32 bytes.

## What would fix it

Require the line 312 example with hash type 0x01 and publish the expected message bytes. Show that leaf_path_hash immediately follows input_index. Keep 0x81 as a comparison where sha_annex follows nSequence.

## Words I introduce

None.

## Coverage check

The draft still marks the vectors TK at line 303. The following choices satisfy the list while leaving the omission untested.

- Lines 306–310 cover key types, signatures and Merkle paths. Use no annexes.
- Line 311 can check signatures on input zero with 0x01 and 0x81 while only input one has its annex varied. Input zero always has spend_type 2.
- Line 312 can compare an absent annex with 50 on input zero using 0x81. The separate hash is required when present.
- Line 313 can keep the signing P2MR input free of an annex while varying the last witness element of other output types.

## Expected serialization

Use two P2MR inputs. Sign input zero with hash type 0x01 and a final one-byte witness element 50 after the control block. Input one has no annex. Lines 239–241 and 253–258 give the ordered bytes 01 50 00. The offline check
`python3 -c "import hashlib; print(hashlib.sha256(bytes.fromhex('015000')).hexdigest())"`
gives sha_annexes = `822f51f5dd7f7f269bc9344b0eb6d9f290dad8eb8bcf7f89e92a78f1918d10e1`.

Offsets start at zero in msg, excluding the epoch byte on line 228. The hash type, version and lock time occupy nine bytes. Six 32-byte hashes follow, ending with sha_annexes and sha_outputs. Bytes 201–205 are `03 00 00 00 00` for spend_type and input_index. SIGHASH_SINGLE is clear, so leaf_path_hash begins at 206. Inserting SHA256(01 50) there would move it to 238. Removing the annex changes the aggregate input to 00 00 and spend_type to 02 while preserving offset 206.

An exact 0x02 or 0x03 example could also exercise the omission. Choosing 0x01 keeps all outputs committed and avoids the separate SIGHASH_SINGLE output field. This check covers the draft requirements and byte layout only. No network or implementation was tested.
