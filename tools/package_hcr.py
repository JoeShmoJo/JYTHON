"""Assemble a movable directory from source files only. Never import the plot scripts."""
import argparse
from pathlib import Path
import shutil
import tempfile

BUNDLE = Path(__file__).resolve().parents[1] / "HCR_IRRM_PLOTS"
FILES = ("salem_years.py", "Salem_years.csv", "hcr_spillway.py", "hcr_outlets.py", "Build_Report.cmd", "README.md", "plot_settings.py", "rebuild_hcr_report.py",
         "hcr_report_export.js", "hcr_report_power.py")
LOCAL = tuple("plot_hcr_irrm_" + name + ".py" for name in
              ("dss", "plotly", "year_overlay", "monthly_volume"))


def assemble(source, watershed):
    dest = watershed.parent / "HCR_Plots_Portable"
    if not watershed.is_dir():
        raise FileNotFoundError(watershed)
    if dest.exists():
        raise FileExistsError("Preserving existing folder " + str(dest))
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp) / dest.name
        folder.mkdir()
        for base, names in [(BUNDLE, FILES), (source, LOCAL)]:
            for name in names:
                shutil.copyfile(base / name, folder / name)
        (folder / "watershed.txt").write_text(watershed.name + "\n", encoding="utf-8")
        folder.rename(dest)
    print("Created", dest)
    print("Copied 14 source and support files plus watershed.txt. No plots run.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("watershed", type=Path)
    args = parser.parse_args()
    assemble(args.source.resolve(), args.watershed.resolve())
