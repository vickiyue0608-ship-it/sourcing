from pathlib import Path

from evaluator import run_case


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    paths = run_case(
        case_path=ROOT / "specs" / "pc_prd_case.json",
        seed_path=ROOT / "data" / "pc_prd_seed_sources.json",
        output_dir=ROOT / "outputs",
        limit=40,
    )
    for label, path in paths.items():
        print(f"{label}: {path}")


if __name__ == "__main__":
    main()
