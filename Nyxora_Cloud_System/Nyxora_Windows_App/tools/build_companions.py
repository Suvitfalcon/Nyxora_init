"""Sync the shared rule engine and build a dependency-free installable VSIX."""
from pathlib import Path
import json
import shutil
import zipfile

ROOT=Path(__file__).resolve().parents[1]
def build():
    rules=(ROOT/'shared/rules.json').read_text(encoding='utf-8')
    for name in ('browser','vscode'):
        folder=ROOT/'companions'/name
        shutil.copyfile(ROOT/'shared/detector.js',folder/'detector.js')
        shutil.copyfile(ROOT/'shared/rules.json',folder/'rules.json')
    (ROOT/'companions/browser/rules.js').write_text('globalThis.NyxoraRules='+rules+';\n',encoding='utf-8')
    manifest='''<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011" xmlns:d="http://schemas.microsoft.com/developer/vsx-schema-design/2011">
<Metadata><Identity Language="en-US" Id="nyxora-local-guard" Version="2.0.0" Publisher="nyxora-local"/><DisplayName>Nyxora Local Guard</DisplayName><Description xml:space="preserve">Opt-in local secret detection for trusted VS Code workspaces.</Description><Categories>Other</Categories><GalleryFlags>Public</GalleryFlags><Properties><Property Id="Microsoft.VisualStudio.Code.Engine" Value="^1.85.0"/><Property Id="Microsoft.VisualStudio.Code.ExtensionDependencies" Value=""/><Property Id="Microsoft.VisualStudio.Code.ExtensionPack" Value=""/><Property Id="Microsoft.VisualStudio.Code.ExecutesCode" Value="true"/></Properties></Metadata>
<Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation><Dependencies/>
<Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/></Assets>
</PackageManifest>'''
    types='''<?xml version="1.0" encoding="utf-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="json" ContentType="application/json"/><Default Extension="js" ContentType="application/javascript"/><Default Extension="md" ContentType="text/markdown"/><Default Extension="vsixmanifest" ContentType="text/xml"/></Types>'''
    target=ROOT/'companions/nyxora-vscode-2.0.0.vsix'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('extension.vsixmanifest',manifest)
        archive.writestr('[Content_Types].xml',types)
        for path in sorted((ROOT/'companions/vscode').iterdir()):
            if path.is_file():
                archive.write(path,'extension/'+path.name)
    print('Companion sources synchronized; VSIX built.')
if __name__=='__main__':
    build()
