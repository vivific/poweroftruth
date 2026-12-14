# Build and migration tools

Python 3.8 or later; standard library only. Run from this directory. Supply your own authorized game files and save data. The PHP server and its deployment configuration are maintained separately.

## Android

Decode a merged 7.0.1 APK with APKTool, retaining the pristine Unity config. The patcher verifies the original file hash. Example (PowerShell):

```powershell
python .\patch_config.py .\rays_src `
  --api https://toraysoffline.voeu.net `
  --cdn https://toraysoffline.voeu.net
```

For the modding-enabled build, set `android:debuggable="true"` on the existing application element in AndroidManifest.xml before rebuilding. This is a manual step, not performed by the patcher. Rebuild and sign with your own key; updates must use the same signing identity as the installed build. ADB access was not verified outside BlueStacks Nougat.

## iOS

Supply the extracted app directory or pristine Data/resources.assets from 7.0.1:

```powershell
python .\patch_ios_config_v0_15.py .\Payload\Rays.app\Data `
  --api https://toraysoffline.voeu.net/ios `
  --cdn https://toraysoffline.voeu.net/ios
```

The patcher verifies the original resource hash and preserves the overall file size. Keep the `.pristine` backup outside the packaged IPA. Repackage and sign using the appropriate method for your device.

## Generate migration fixtures (optional)

The deployed fixture set is not included. These historical development tools reconstruct fixtures from a locally authorized complete OfflineData archive; the optional original transfer capture supplies recollection character-to-series mappings. The converter is experimental, not a guarantee of exact reproduction of the final deployed fixtures. Review its report, the generated records, and all personal data before any deployment.

```powershell
python .\build_complete_save.py '.\Complete Rays Save.zip' `
  --capture .\raysofflinelogin `
  --out .\complete_fixtures `
  --authorized-local-data

python .\repair_order2.py .\complete_fixtures

python .\match_asteria_v0_17.py .\HomeIllustration.json `
  --fixtures .\complete_fixtures
```

`schema.json` and `capture_parser.py` must remain beside the save converter. `repair_order2.py` restores nested equipment and party references. The converter preserves existing scenario voice pack ownership; the four expected IDs for the complete save were 191226, 2107091, 2204181 and 2304219. Verify those in your own data.

The Asteria patcher matches 698 illustrations to 696 distinct backgrounds. Four original backgrounds are absent from the Rays master data and have deliberate substitutes. It also enables illustration editing. `mapping/` contains the final generated ID pairs and audit. To patch a local save instead, use `--save .\OfflineData\Data`. Omit both flags to generate an audit only.