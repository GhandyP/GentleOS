# Debian Gentle reference VM

The reference guest is disposable and separate from the later ISO build. The official `debian-13.8.0-amd64-netinst.iso` passed verification: Debian CD signing key fingerprint `DF9B9C49EAA9298432589D76DA87E80D6294BE9B`, SHA-512 `825d85a068532854f81c2d99a1890d8dfa969beeafd2ace976d86fb22ca5a3b0e4012f8b681682e668db3b883bd5f4e3dcdbdb2685f945a27aef0230558eaadb`.

| Guest resource | Reference setting |
|---|---|
| Machine | QEMU Q35, KVM, 4 vCPU |
| Firmware | OVMF UEFI, separate writable variable store; Secure Boot is not a requirement |
| Memory | 4 GiB |
| Disk | 32 GiB sparse QCOW2 in `.local-vm/` |
| Network | QEMU user-mode NAT, no port forwarding |
| Host access | No shared folders, host disks or device passthrough |

Install without a desktop task. Create a normal guest account, and confirm how it can deliberately obtain administrative privileges. Do not put passwords, provider tokens or guest state in Git. After installation, detach the ISO and run these checks inside the guest:

```sh
grep -Fx 'VERSION_CODENAME=trixie' /etc/os-release
apt-cache policy | grep trixie-security
```

Run `apt-get update` as the authorized guest administrator and check that the security repository responds without errors. Reboot, confirm a local console login and shut the VM down before taking a baseline snapshot. Record outcomes in the T1 log in `odd/tasks/debian-gentle.md`.

**Current evidence:** QEMU/KVM with OVMF reached the UEFI installer menu; `qemu-img info` confirmed the 32 GiB virtual disk. The unattended install targeting `/dev/vda` in the guest was stopped when VM work was deferred. Do not use the partial disk as a verified baseline. Its preseed, random disposable guest password and serial log stay under the ignored `.local-vm/` directory. Installed-system boot, console login and update checks remain pending. A clean QEMU exit alone does not prove a working installed guest.
