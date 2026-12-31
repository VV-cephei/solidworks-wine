"""Audit vendor media before allowing the core MSI to change the prefix."""
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

VENDOR_PACKAGES = (
    ('VBA 7.1', 'PreReqs/VBA/vba71.msi'),
    ('VBA English resources', 'PreReqs/VBA/vba71_1033.msi'),
    ('VSTA 2022', 'PreReqs/VSTA17/vsta_setup.exe'),
    ('CEF for SOLIDWORKS', 'swcef/CEF for SOLIDWORKS Applications.msi'),
)
LOGIN_PACKAGE = 'swloginmgr/SOLIDWORKS Login Manager.msi'
CORE_FILES = (
    'sldim/sldim.xml',
    'swwi/data/solidworks.msi',
    'swwi/data/1033.mst',
    'swwi/data/spatialiop.zip',
    'swwi/data/i386_B~1.cab',
    LOGIN_PACKAGE,
)


def nonempty_file(path: Path):
    return path.is_file() and path.stat().st_size > 0


def missing_media_files(media: Path, include_vendor=True):
    """Fixed inputs for this release. Return only public, media-relative names."""
    names = CORE_FILES + (tuple(name for _, name in VENDOR_PACKAGES) if include_vendor else ())
    return [name for name in names if not nonempty_file(media / name)]


def missing_toolbox_files(media: Path):
    catalog = media / 'sldim/sldim.xml'
    if not catalog.is_file():
        raise ValueError(f'Media catalog is missing: {catalog}')
    try:
        root = ET.parse(catalog).getroot()
    except ET.ParseError:
        raise ValueError('The media catalog is not valid XML.') from None
    names = {node.findtext('FileName') for node in root.findall('.//SourceFile')
             if node.findtext('SourcePath', '').lower() == 'toolbox'}
    if not names:
        raise ValueError('The media catalog contains no Toolbox source files.')
    if any(not name or '/' in name or '\\' in name or not name.lower().endswith('.zip')
           for name in names):
        raise ValueError('Unexpected Toolbox archive name in the media catalog.')
    return [str(media / 'toolbox' / name) for name in sorted(names)
            if not nonempty_file(media / 'toolbox' / name)]


def spatial_payload_issues(archive: Path, target: Path):
    issues = []
    with zipfile.ZipFile(archive) as package:
        for info in package.infolist():
            if info.is_dir():
                continue
            relative = Path(info.filename.replace('\\', '/'))
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('Spatial archive contains an unsafe member path.')
            path = target / relative
            if not path.is_file() or path.stat().st_size != info.file_size:
                issues.append(str(relative))
    return issues
