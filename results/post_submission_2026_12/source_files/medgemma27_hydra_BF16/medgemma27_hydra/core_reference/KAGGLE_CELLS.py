from pathlib import Path
import os, sys, shutil, zipfile, subprocess

PROFILE = "bf16_dual"  # fallback: "fp32_sharded" (new run, never merge)
os.environ["MEDGEMMA_PROFILE"] = PROFILE
os.environ.pop("MEDGEMMA_RESULT_DIR", None)
os.environ["ARR_MEDGEMMA_RUN"] = "YES"
root = Path("/kaggle/working/medgemma_4b_arr21_kaggle_v3")
runner = root / "medgemma_arr21_runner.py"
if not runner.is_file():
    archives = list(Path("/kaggle/input").rglob("medgemma_4b_arr21_kaggle_FIXED_v3.zip"))
    if archives:
        assert len(archives) == 1
        with zipfile.ZipFile(archives[0]) as z:
            z.extractall("/kaggle/working")
    else:
        candidates = [p for p in Path("/kaggle/input").rglob("medgemma_arr21_runner.py") if p.parent.name == root.name]
        assert len(candidates) == 1, "Attach the corrected v3 dataset"
        shutil.copytree(candidates[0].parent, root, dirs_exist_ok=True)
assert runner.is_file()
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "-r", str(root / "requirements.txt")])
subprocess.check_call(["nvidia-smi"])
subprocess.check_call([sys.executable, str(runner), "--validate-only"])
subprocess.check_call([sys.executable, str(root / "test_offline.py")])


# %%

subprocess.check_call([sys.executable, "-u", str(runner), "--smoke"])

# %%

# Run ONLY after both smoke workers report SMOKE_VALIDATION=PASS.
subprocess.check_call([sys.executable, "-u", str(runner), "--run"])

# %%

from IPython.display import FileLink, display
subprocess.check_call([sys.executable, str(runner), "--export"])
display(FileLink(f"/kaggle/working/medgemma_4b_arr21_v3_{PROFILE}_results.zip"))
