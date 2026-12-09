# IPC Evidence Lab (2.9)

## XML comparison

Load two authorized UTF-8 XML exports (max. 2 MiB each). The comparator preserves explicitly named values recognized by the three existing cross-generation GM display hints. It distinguishes enabled/disabled transitions, equivalent boolean representations, added/removed records and ambiguous entries. Repeated occurrences are deliberately unresolved. It displays original and after file SHA-256 hashes and exports a JSON comparison. XML-decoded values are not literal file bytes. Unknown fields are not compared. No verified UDD firmware mapping or vehicle identity is established, and the report is not a full configuration diff or coding file.

## Encrypted evidence archive

1. Export a case from IPC Safety Vault.
2. Open IPC Evidence Lab, select Encrypt archive, and load the verified audit JSON.
3. Optionally add the original and after export files (max. 2 MiB each). They are opaque evidence, not automatically verified as originating from that vehicle.
4. Choose a unique strong passphrase (12–256 characters) and confirm it. Save the .odsafe archive on a separate storage device.
5. Use Verify archive to authenticate and inspect it. The audit chain and attachment SHA-256 hashes are checked. The files can be downloaded byte-for-byte, but are never automatically imported or sent to the ECU.

Format v1 uses AES-256-GCM, independent random 16-byte salt and 12-byte nonce, scrypt (N=32768, r=8, p=1) and authenticated format header. There is no password recovery. A weak password can still be guessed offline. Encryption protects the exported archive, not the SQLite database, unencrypted source files or decrypted content in application memory. Password widgets and uploads are session data, not secure memory. Close the local session after use; removing session entries is not secure erasure. Only use a trusted single-user computer. The archive is not a digital signature proving vehicle origin. Archive size is limited, JSON duplicate keys are rejected and no filesystem extraction is performed. Keep independent backup copies.

## Safety and tests

Actual IPC coding and automatic ECU recovery remain unavailable. New regression tests cover byte-exact archive round trips, unique ciphertexts, authentication failure, malformed input, named XML value comparisons and UI mode selection in English. Hardware is not required for these tests.
