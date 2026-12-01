"""python -m ingestion.run"""

from ingestion.pipeline import run_ingestion


def main() -> None:
    summary = run_ingestion()
    print(summary)


if __name__ == "__main__":
    main()
