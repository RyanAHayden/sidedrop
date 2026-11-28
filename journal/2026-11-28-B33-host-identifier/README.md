# B33: Host identifier in the Apple TV pairing record

Status: done in code and tests. Not checked against a real Apple TV yet; that needs a fresh pairing of the office TV.

## Why

pymobiledevice3 names the host by uuid3 of platform.node() (generate_host_id) at pair-verify, unless the record has host_identifier. Its RemotePairingManualPairingService.save_pair_record (manual pairing, which Pair Apple TV uses) writes public_key, private_key, remote_unlock_host_key and the peer altIRK, but no host_identifier. The device-initiated pairing path does write one.

On 2026-11-28 (F44b) a record paired from omarchy-desktop was refused at pair-verify when the container was named truenas.

## What was done

- tvpair.py: keep_host_identifier(record, host_id) adds host_identifier to the plist record if it is missing. An existing one wins. The file is written to a .tmp file, then replaced.
- tvpair.py: pair_child calls it after pairing, with service.pair_record_path and service.identifier (the id the TV was paired with, generate_host_id() at pairing time). run() now returns the service.
- test_app.py: the fake pairing child writes a real plist record and calls tvpair.keep_host_identifier. The test checks that the record holds host_identifier and that an existing one is not overwritten.

## Checked

- With the real pymobiledevice3 (no TV): RemotePairingManualPairingService('PAIR-ID-1', addr, port) gives a pair_record_path under $XDG_DATA_HOME/pymobiledevice3, and identifier == generate_host_id().
- After keep_host_identifier, a new service's pair_record has host_identifier.
- tvinstall's authTag match uses the TV's advertised identifier and altIRK, not the host id, so it is unaffected.

## Not verified

- A real pairing with an Apple TV, then an install from a container with a different hostname. This needs the physical Apple TV and a fresh pairing (re-pairing the office TV on the NAS), so it was not done unattended.
- Records paired before this change still lack host_identifier until they are paired again. The existing office TV record on the NAS was not changed.
