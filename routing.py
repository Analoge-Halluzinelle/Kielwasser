import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

DEFAULT_EXPORT_FILENAME = "fb_export.gpx"


def find_java_executable(explicit_java: Path | None = None) -> str:
  """Findet eine Java-11+-Executable (inkl. Oracle javapath / Java 27)."""
  if explicit_java is not None:
    if not explicit_java.is_file():
      raise FileNotFoundError(f"Angegebene java.exe nicht gefunden: {explicit_java}")
    return str(explicit_java.resolve())

  candidates: list[Path] = []

  javapath = Path(r"C:\Program Files\Common Files\Oracle\Java\javapath\java.exe")
  if javapath.is_file():
    candidates.append(javapath)

  for env_var in ("JAVA_HOME", "JDK_HOME"):
    val = os.environ.get(env_var)
    if val:
      p = Path(val)
      if p.is_file():
        candidates.append(p)
      elif (p / "bin" / "java.exe").is_file():
        candidates.append(p / "bin" / "java.exe")

  search_roots = [
      Path(r"C:\Program Files\Java"),
      Path(r"C:\Program Files\Eclipse Adoptium"),
      Path(r"C:\Program Files\Microsoft"),
      Path(r"C:\Program Files\Semeru"),
      Path(r"C:\Program Files\Amazon Corretto"),
      Path(r"C:\Program Files\BellSoft"),
  ]

  for root in search_roots:
    if not root.is_dir():
      continue
    for sub in sorted(root.iterdir(), reverse=True):
      name_l = sub.name.lower()
      if "jdk-8" in name_l or "jre1.8" in name_l or "1.8.0" in name_l:
        continue
      java_exe = sub / "bin" / "java.exe"
      if java_exe.is_file():
        candidates.append(java_exe)

  for cand in candidates:
    try:
      ver_proc = subprocess.run(
          [str(cand), "-version"],
          capture_output=True,
          text=True,
          check=False,
      )
      out = (ver_proc.stderr or ver_proc.stdout).strip()
      match = re.search(r'version "(?:1\.)?(\d+)', out)
      if match and int(match.group(1)) >= 11:
        return str(cand.resolve())
    except OSError:
      continue

  which_java = shutil.which("java")
  return which_java if which_java else "java"


def resolve_input_gpx(raw_path: str | None, base_dir: Path) -> Path:
  """Löst den Pfad zur Eingabe-GPX auf (Standard: gpx/fb_export.gpx)."""
  if raw_path is None:
    default_gpx = base_dir / "gpx" / DEFAULT_EXPORT_FILENAME
    if default_gpx.is_file():
      return default_gpx.resolve()
    raise FileNotFoundError(
        "Kein Eingabepfad angegeben und Standarddatei nicht gefunden:"
        f" '{default_gpx}'"
    )

  candidate = Path(raw_path)
  if candidate.is_file():
    return candidate.resolve()

  in_gpx_dir = base_dir / "gpx" / raw_path
  if in_gpx_dir.is_file():
    return in_gpx_dir.resolve()

  raise FileNotFoundError(f"Eingabe-GPX nicht gefunden: '{raw_path}'")


def parse_two_point_gpx(
    gpx_path: Path,
) -> tuple[tuple[float, float], tuple[float, float], str | None]:
  """Extrahiert genau zwei Koordinatenpunkte (lat, lon) aus einer GPX-Datei."""
  tree = ET.parse(gpx_path)
  root = tree.getroot()

  ns_uri = ""
  if root.tag.startswith("{"):
    ns_uri = root.tag[1:].split("}")[0]
  ns = {"gpx": ns_uri} if ns_uri else {}

  def find_all(tag: str):
    return root.findall(f".//gpx:{tag}", ns) if ns else root.findall(f".//{tag}")

  route_name_elem = (
      root.find("gpx:rte/gpx:name", ns) if ns else root.find("rte/name")
  )
  if route_name_elem is None:
    route_name_elem = (
        root.find("gpx:trk/gpx:name", ns) if ns else root.find("trk/name")
    )
  route_name = (
      route_name_elem.text.strip()
      if route_name_elem is not None
      and route_name_elem.text
      and route_name_elem.text.strip()
      else None
  )

  points: list[tuple[float, float]] = []
  for tag in ("rtept", "wpt", "trkpt"):
    for elem in find_all(tag):
      lat_str = elem.attrib.get("lat")
      lon_str = elem.attrib.get("lon")
      if lat_str is None or lon_str is None:
        continue
      lat = float(lat_str)
      lon = float(lon_str)
      if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise ValueError(
            f"Ungültige Koordinaten in {gpx_path.name}: lat={lat}, lon={lon}"
        )
      points.append((lat, lon))
    if points:
      break

  if len(points) != 2:
    raise ValueError(
        f"Erwartet genau 2 Punkte in '{gpx_path.name}', gefunden: {len(points)}."
    )

  return points[0], points[1], route_name


def extract_track_coords(gpx_path: Path) -> list[tuple[float, float]]:
  """Liest berechnete Koordinaten (lat, lon) aus einer von BRouter erzeugten GPX-Datei."""
  tree = ET.parse(gpx_path)
  root = tree.getroot()

  ns_uri = ""
  if root.tag.startswith("{"):
    ns_uri = root.tag[1:].split("}")[0]
  ns = {"gpx": ns_uri} if ns_uri else {}

  trkpts = root.findall(".//gpx:trkpt", ns) if ns else root.findall(".//trkpt")
  coords: list[tuple[float, float]] = []
  for pt in trkpts:
    lat_str = pt.attrib.get("lat")
    lon_str = pt.attrib.get("lon")
    if lat_str is not None and lon_str is not None:
      coords.append((float(lat_str), float(lon_str)))
  return coords


def run_brouter(
    start: tuple[float, float],
    end: tuple[float, float],
    jar_path: Path,
    segment_dir: Path,
    profile_dir: Path,
    profile_name: str,
    java_exe: str,
) -> list[tuple[float, float]]:
  """Führt BRouter 1.7.10 in einem temporären Verzeichnis aus und liefert die Route als (lat, lon)-Liste."""
  if not jar_path.is_file():
    raise FileNotFoundError(f"BRouter-JAR nicht gefunden: {jar_path}")
  if not segment_dir.is_dir():
    raise FileNotFoundError(f"Segment-Ordner nicht gefunden: {segment_dir}")
  if not profile_dir.is_dir():
    raise FileNotFoundError(f"Profil-Ordner nicht gefunden: {profile_dir}")

  lat_from, lon_from = start
  lat_to, lon_to = end
  lonlats_arg = f"{lon_from:.6f},{lat_from:.6f};{lon_to:.6f},{lat_to:.6f}"

  with tempfile.TemporaryDirectory(prefix="brouter_run_") as tmp_dir_str:
    tmp_dir = Path(tmp_dir_str)
    cmd = [
        java_exe,
        "-jar",
        str(jar_path),
        str(segment_dir),
        str(profile_dir),
        "tris",
        profile_name,
        lonlats_arg,
    ]

    proc = subprocess.run(
        cmd,
        cwd=tmp_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    gpx_candidates = sorted(tmp_dir.glob("*.gpx"))
    if not gpx_candidates:
      details = (proc.stderr or proc.stdout).strip()
      raise RuntimeError(
          "BRouter hat keine GPX-Datei erzeugt (Exit-Code"
          f" {proc.returncode}, Java: {java_exe}): {details}"
      )

    coords = extract_track_coords(gpx_candidates[0])
    if len(coords) < 2:
      details = (proc.stderr or proc.stdout).strip()
      raise RuntimeError(
          f"Zu wenige Routenpunkte ({len(coords)}) in BRouter-Ausgabe. Details:"
          f" {details}"
      )

    return coords


def sanitize_name(raw: str) -> str:
  """Bereinigt Steuerzeichen für XML-Namen."""
  return re.sub(r"[\x00-\x1f]+", " ", raw).strip()


def write_freeboard_route_gpx(
    coords: list[tuple[float, float]],
    out_path: Path,
    route_name: str,
) -> None:
  """Schreibt eine GPX 1.1-Datei mit <rte>/<rtept>, damit Freeboard-SK sie als Route importiert."""
  gpx = ET.Element(
      "gpx",
      {
          "version": "1.1",
          "creator": "Local-Boatrouter",
          "xmlns": "http://www.topografix.com/GPX/1/1",
      },
  )

  rte = ET.SubElement(gpx, "rte")
  ET.SubElement(rte, "name").text = sanitize_name(route_name)

  for idx, (lat, lon) in enumerate(coords, start=1):
    rtept = ET.SubElement(
        rte,
        "rtept",
        {"lat": f"{lat:.6f}", "lon": f"{lon:.6f}"},
    )
    ET.SubElement(rtept, "name").text = f"WP{idx:03d}"

  out_path.parent.mkdir(parents=True, exist_ok=True)
  tree = ET.ElementTree(gpx)
  ET.indent(tree, space="  ")
  tree.write(out_path, encoding="utf-8", xml_declaration=True)


def main() -> None:
  repo_dir = Path(__file__).resolve().parent
  brouter_dir = repo_dir / "Brouter"

  default_jar = brouter_dir / "brouter-1.7.10-all.jar"
  default_segments = brouter_dir / "segments4"
  default_profile_dir = brouter_dir / "profiles2"
  default_profile_file = default_profile_dir / "waterway_nomod.brf"

  parser = argparse.ArgumentParser(
      description=(
          "Berechnet aus einer 2-Punkt-GPX eine Freeboard-SK-kompatible"
          " Routen-GPX über BRouter."
      )
  )
  parser.add_argument(
      "gpx_input",
      nargs="?",
      default=None,
      help=(
          "Optionaler Pfad zur 2-Punkt-GPX-Datei (Standard ohne Angabe:"
          " gpx\\fb_export.gpx)"
      ),
  )
  parser.add_argument(
      "--out",
      type=Path,
      default=None,
      help=(
          "Optionaler Ausgabepfad (Standard: <eingabedatei>_routed.gpx im"
          " selben Ordner)"
      ),
  )
  parser.add_argument("--jar", type=Path, default=default_jar)
  parser.add_argument("--segments", type=Path, default=default_segments)
  parser.add_argument("--profile-dir", type=Path, default=default_profile_dir)
  parser.add_argument("--profile", type=Path, default=default_profile_file)
  parser.add_argument(
      "--java",
      type=Path,
      default=None,
      help="Optionaler direkter Pfad zu einer Java-11+-Executable (java.exe)",
  )
  args = parser.parse_args()

  input_gpx = resolve_input_gpx(args.gpx_input, repo_dir)
  start, end, source_name = parse_two_point_gpx(input_gpx)
  java_exe = find_java_executable(args.java)

  profile_name = args.profile.stem
  routed_coords = run_brouter(
      start=start,
      end=end,
      jar_path=args.jar,
      segment_dir=args.segments,
      profile_dir=args.profile_dir,
      profile_name=profile_name,
      java_exe=java_exe,
  )

  out_path = (
      args.out.resolve()
      if args.out is not None
      else input_gpx.with_name(f"{input_gpx.stem}_routed.gpx")
  )
  route_title = source_name or f"{input_gpx.stem} (routed)"
  write_freeboard_route_gpx(routed_coords, out_path, route_name=route_title)

  print(f"Fertig: {out_path} ({len(routed_coords)} Routenpunkte)")


if __name__ == "__main__":
  main()