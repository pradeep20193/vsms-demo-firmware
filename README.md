# vsms-demo-firmware

**Dummy firmware for the VSMS end-to-end intake test. Nothing here runs on a vehicle.**

Each build is made by `tools/make_demo.py` from a tag `<COMPONENT>-<VERSION>[-hw<REV>][-<variant>]`:
a 16 KB payload (bin, or Intel HEX for bootloaders), `manifest.json` and a `.sha256` file.

| Component | Name | Published to |
|---|---|---|
| BMS01 | BMS Application SW | GitHub releases (this repo); B1 tags from `main`, B2 tags (`-hw2.0`) from branch `hw2` |
| BL02 | BMS Bootloader | JFrog generic repo `vsms-demo-generic` (GitHub Action, needs secrets `JFROG_URL`, `JFROG_DEPLOY_TOKEN`) |
| BU | ABS Application SW | Google Artifact Registry generic repo `vsms-demo-generic` (`tools/gar_publish.sh` in Cloud Shell) |
| BL05 | VCU BCM bootloader | GitHub releases (this repo) |

Variants for the negative tests: `badsha`, `nomanifest`, `badversion`, `wronghw`, `republish`, `nosig` (see the script).
