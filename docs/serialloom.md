# FLEX Remote Control with Secure Boot enabled

**Pilot, 2026-12-16.** Test a dedicated SerialLoom virtual null-modem pair on the Windows PC.
The examples put FLEX Remote Control on COM5 and the probe on COM6.
Reserve all existing instrument ports. The live PSA PC has its Microtrac Sync analyzer on COM3;
the earlier service archive used COM1 for an analyzer and COM2 for an ASVR.
Record the original FLEX settings before the test.

**Live check, 2026-12-16:** the verified pilot pair is **COM4 for FLEX and COM5 for the probe**.
It passed both directions from the desktop and over SSH with Secure Boot enabled. Use these
actual port names on this PC in place of the examples below. See the [commissioning record](commissioning.md).

## Windows deployment

From GitHub Actions, open the successful **FLEX link pilot** run on main and download the
**PSA-FLEX-Link-x64** artifact. Extract it, read [START HERE](../installer/flex_link_guide.txt) and
run the PSA FLEX Link setup. It includes a private Python, pySerial and a separate SerialLoom installer.
Use **Start > PSA FLEX Link > Test FLEX link** for the guided test. The report goes to
`%LOCALAPPDATA%\PSA FLEX Link`. The commands below are for testing directly from source.

To build locally with Python 3.14 and NSIS 3, run `python installer/build_flex_link.py`.
The setup and deployment ZIP appear in `dist/`.

## Why this pair

The reported com0com load failure is consistent with Windows driver signing policy. The exact cause
would require the device error or Code Integrity event. SerialLoom's default USB mode uses a signed
usbip-win2 controller and filter, then Windows' usbser.sys for each virtual COM port. Its installer
requires administrator rights and is unsigned. A site policy blocking that installer rules out this
build unless IT approves it. Keep Secure Boot and normal driver enforcement enabled throughout.

The v0.5.1 release bundles usbip-win2 0.9.8.1. Its filter INF targets x64 build 18362 and up,
so use Windows 10 1903 or later, or Windows 11 x64. The USB filter targets USB 3 root hubs.
Install during downtime with FLEX closed and confirm the PC's existing devices still work afterward.

[SerialLoom release](https://github.com/RahulP5/SerialLoom/releases/tag/v0.5.1) ·
[USB implementation and limits](https://github.com/RahulP5/SerialLoom/blob/v0.5.1/docs/USB_PORTS.md) ·
[Microsoft driver signing policy](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/kernel-mode-code-signing-policy--windows-vista-and-later-)

## Prepare the PC

1. In elevated Windows PowerShell check the build, architecture, Secure Boot and current port assignments.
   Confirm x64, build 18362 or higher and `True`. Record any existing usbip-win2 installation.

   ```powershell
   Get-CimInstance Win32_OperatingSystem | Select-Object Caption, BuildNumber, OSArchitecture
   Confirm-SecureBootUEFI
   Get-PnpDevice -Class Ports | Select-Object Status, FriendlyName
   Get-PnpDevice | Where-Object FriendlyName -Like '*USBip*'
   ```

2. Download `SerialLoom_0.5.1_x64-setup.exe` from the release above. From its folder check the
   SHA-256 against GitHub's release digest. Proceed only on a match and with an approved installer.

   ```powershell
   $expected = '76f883fb7ecca472963ded976856577bb8af2581db5ce02ac6087e8f3c1aab80'
   (Get-FileHash .\SerialLoom_0.5.1_x64-setup.exe -Algorithm SHA256).Hash -eq $expected
   ```

3. Install using the default USB backend. Check Device Manager for a healthy USBip emulated host
   controller. Check both bundled catalogs in the default installation folder. Expect two valid
   Microsoft Windows Hardware Compatibility Publisher signatures. If the installer reused an existing
   controller, check the active driver versions and signers in Device Manager as well.

   ```powershell
   Get-ChildItem "$env:ProgramFiles\SerialLoom\usbip\driver\*.cat" |
       Get-AuthenticodeSignature | Select-Object Path, Status, @{n='Signer';e={$_.SignerCertificate.Subject}}
   Confirm-SecureBootUEFI
   ```

4. In the FLEX desktop account, choose **Virtual pair**. Select two unused numbers, e.g. COM5 and
   COM6, and confirm the connection is running with only those two endpoints. The manual shows
   COM1–COM16 in FLEX's selector. Check reservations from previous installations before assigning numbers.
   The program must keep running in the tray. Its helper service lets any signed-in user change virtual
   ports. For a shared PC, remove the helper via Settings after provisioning and test startup under
   the normal user account. Leave automation off. [Helper permissions](https://github.com/RahulP5/SerialLoom/blob/v0.5.1/docs/AUTOMATION.md)

## Test the link

Use a normal PowerShell window from the checkout. The [standalone probe](../tools/flex_link.py) needs
Python 3.9+ and pySerial. With the Windows Python launcher, set up once from the repository root.
Skip the first two commands if the checkout already has a developer environment with the test dependencies.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install pyserial==3.5
.\.venv\Scripts\python.exe tools\flex_link.py ports
```

Use a dedicated instrument-mode shell (`PSAT_MODE` unset or `instrument`). The listing opens no ports.
Both selected ports must show `serialloom: true`. The probe checks USB ID 1209:0001 and the parent
serial pattern SL plus ten hex digits. Those identify candidate devices. Verify the actual route in
SerialLoom before testing. If identification fails, inspect `python -m serial.tools.list_ports -v`
using the same interpreter. The device ID alone is shared with other projects.

| Check | Where | Pass condition |
|---|---|---|
| 1. Close FLEX and other clients of the pair. Run `.\.venv\Scripts\python.exe tools\flex_link.py pair COM5 COM6`. | Desktop | Both ports open together and bytes cross in both directions. Both handles close. |
| 2. Start FLEX. In Configuration > Hardware Configuration > Remote Control choose COM5, 115200 baud and CR LF for returned data. Open the live measurement display and choose Tools > Enable Remote Control. | Desktop | FLEX shows Remote Control Active. Check that the analyzer communicates normally. |
| 3. With FLEX idle, run `.\.venv\Scripts\python.exe tools\flex_link.py ping COM6`. | Desktop | One ASCII `1` goes out, then one `K` comes back after roughly two seconds. Compare with SerialLoom's monitor. |
| 4. Keep the desktop session running and repeat step 3 from an SSH shell on the PC. | SSH | The same `K` and normal elapsed time. Use the same Python environment or one accessible to the SSH account. |
| 5. Close FLEX before signing out or rebooting. Repeat with the normal user and another authorized account. | Desktop, then SSH | Verify Secure Boot, pair numbers, routing, FLEX enable state and the ping after each restart or account change. Record any manual startup steps. |

The ping opens only the psat end at 115200 8N1 with flow control off. It sends no terminator.
The six-second total timeout accommodates FLEX's delay. SerialLoom documents early empty reads with
interval timeouts, so the probe disables them. The virtual driver always reports CTS asserted.
Hardware flow control or unusual FLEX-side timeout handling could prevent a successful exchange.

Only `K` passes. `D` indicates a reply outside live measurement. On `L`, leave the operator in control.
For `E` or `N`, check the FLEX display and logs. For silence or extra bytes, inspect both directions
in the monitor, the selected pair and Remote Control state before another test. The probe never
retries or sends `R`. These byte meanings come from [FLEX 12.2.0 observations](flex_remote_control.md)
and await live confirmation. The equipment manual (SW0007, pp. 19–20) covers setup only.

Record the Windows build, Secure Boot result, versions, pair, JSON output, desktop/SSH context and
restart behavior in the phase 1 notes. A successful ping validates this link only.

**Restore after the pilot.** Disable Remote Control if enabled for the test, restore the original
FLEX settings and close FLEX before removing the test pair. Reopen FLEX and verify normal local use.
If the driver or session model is unsuitable, [Eltima VSPD](https://www.eltima.com/products/vspdxp/)
offers a paid virtual pair with signed drivers and modem-line emulation. Verify that package on the PC
before purchase. The probe's device check is specific to SerialLoom.
