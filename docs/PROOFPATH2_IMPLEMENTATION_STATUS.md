# ProofPATH2 prototype update (31 October 2026)

**Target repository: `bh00mi-11/ProofPath2` ONLY.**

This update was built from the user-provided `ProofPATH-main.zip` and the user-provided Seva First PPTX. It is an experimental, synthetic-data prototype. The new repository was empty at review time and the connected GitHub account had read-only access (`pull=true`, `push=false`). **This package has not been pushed to GitHub.**

## Implemented in this update

| Capability | Actual implementation | Important limitation |
| --- | --- | --- |
| Evidence Passport | New owner-scoped `GET /api/cases/{case_id}/passport` produces a JSON metadata manifest with recorded SHA-256, size, ingestion time, observation provenance and PDF-generation events. | Contains sensitive filenames; it does not include original files, sign the manifest, or certify authenticity. |
| Integrity verification | Re-hashes on-disk vault files and reports MATCH, MISMATCH, MISSING or UNREADABLE. Compare saved entries using `POST /api/cases/{case_id}/passport/verify`. | Only checks against the server's current vault, not against an independently trusted acquisition device. |
| Provenance Ladder | Labels user-created observations as USER_REPORTED. Explicit owner review moves the record to USER_REVIEWED via an immutable review row. | Client-provided `source_type` is not trusted as external verification. SYSTEM_EXTRACTED/EXTERNALLY_CONFIRMED are *not* automatically asserted. |
| Disclosure history | Successful PDF generation records recipient profile, timestamp and the generated PDF's SHA-256; visible on Passport screen. | This is generation history, not evidence anyone received, opened, or shared the file. |
| Privacy Red-Team Lab | Compiles a draft PDF in memory, scans extractable text and PDF metadata for user-selected forbidden phrases, excludes original media attachments and returns a report. | No visual/OCR redaction certification. Passing means **only the implemented checks passed**; human review remains essential. |
| Actual field toggles | Selection in Privacy Lens now reaches the backend and restricts corresponding PDF fields below each recipient's own server-side allowlist. | Recipient policy always overrides user selection. Raw evidence attachments still excluded. |
| Demo scenario | A new one-click synthetic case contains a plausible claim and two conflicting timestamps; Time Machine can exclude the conflicting file without mutating baseline. | Fictional case only; not proof of effectiveness on real incidents. |
| Expo interface | New Evidence Passport route, file integrity cards, provenance reviews, manifest download, disclosure history, direct Evidence Vault link, Privacy Red-Team preflight before PDF export. | Full native/web run was not independently verified in this environment because frontend dependencies were unavailable. |

## Present in the provided ZIP, not newly built here

- Evidence Vault, duplicate checks and SHA-256 hashing.
- Time Machine scenario evaluation and Stress Test.
- Recipient-aware PDF generator, server-side allowlists and basic redacted-term verification.
- Legal Context Mapper, informational remedies and Next-Step Navigator.
- Accountability Trail with internal admin review.
- Guardian UI and API prototype; guardian contacts/sessions are deliberately disabled for authenticated deployments until per-user isolation and alert safety are addressed.
- English/Hindi/Marathi interface support was present in the base ZIP; newly added Passport labels are English only.

## Not implemented or not validated

- Production-ready encryption, threat modeling, access review, secure retention and deletion guarantees.
- Automatically delivered trusted-contact alerts, police dispatch, or emergency response.
- Verified real-world evidence provenance or external confirmation.
- Legal certification, BSA Section 63 certificates, judicial admissibility, or automated legal advice.
- Automatic takedown requests or integration with a police/NGO system.
- End-to-end field pilot, acceptance by external institutions, or quantified survivor outcomes.
- A portable raw-evidence custody archive. Current Passport is a metadata manifest only.

## Test report

- `cd backend && PYTHONPATH=. pytest -q tests/test_passport_privacy_lab.py`: **4 passed** on 31 Oct 2026 (synthetic scenarios).
- Full inherited suite: **54 passed, 10 failed, 8 errors** on 31 Oct 2026, primarily from pre-existing test fixture and authentication assumptions. Do not claim that the entire suite passes.
- Modified TypeScript/TSX files were checked with the TypeScript parser and had no syntax diagnostics. Full type checking/Expo bundling were **not completed**, since a clean npm installation was unavailable here.

## Judge-ready demonstration path

1. Sign up with a fictional email and demo password; select **Try the 60-second fictional demo** on Home.
2. Show two conflicting timestamps and the `CONFLICTED` label in Time Machine.
3. Exclude one disputed record temporarily. Show `SUPPORTED` in the scenario and demonstrate the original state remains unchanged.
4. Open **Evidence Passport**, run file integrity verification, and review a recorded observation. Explain that user review is not independently confirmed truth.
5. Open **Share Safely**, select a recipient and fields, run the **Privacy Red-Team Lab**, confirm the recipient, export a PDF and inspect the generated report.
6. Return to Evidence Passport to show a new disclosure-generation record and digest.

## Publish to the NEW GitHub repository

**Requires a GitHub account with write access to `bh00mi-11/ProofPath2`**. The connected ChatGPT GitHub account currently has only read access.

Using a machine with Git installed:

```bash
git clone https://github.com/bh00mi-11/ProofPath2.git
cd ProofPath2
# Unzip the supplied ProofPATH2_Prototype_Updated.zip directly into this empty folder.
git add .
git commit -m "Add ProofPATH evidence passport and privacy red-team prototype"
git push -u origin main
```

If the repo owner prefers a PR, create a feature branch in that **same** repository once it contains a first commit. Do not use any other repository as a source or destination. A GitHub ZIP uploaded as one file is **not** equivalent to committing the extracted source files.

## Startup

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```bash
cd mobile
npm install
npx expo install expo-file-system expo-sharing
npx expo start --clear
```

Create `mobile/.env` from `mobile/.env.example` and set a **reachable** `EXPO_PUBLIC_API_BASE_URL`. Backend authentication is mandatory. Use synthetic records only, especially on public deployments. Do not use this build to store actual survivor evidence without a security, privacy and legal audit.
