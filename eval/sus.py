import csv
from pathlib import Path
from statistics import mean
import sys


def score(answers: list[int]) -> float:
    if len(answers) != 10 or any(value not in range(1, 6) for value in answers):
        raise ValueError("Provide exactly ten SUS ratings from 1 to 5.")
    return 2.5 * sum(value - 1 if i % 2 == 0 else 5 - value for i, value in enumerate(answers))


def main(path: Path) -> None:
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    results: dict[str, float] = {}
    for row in rows:
        code = row["respondent"].strip()
        if not code or code in results:
            raise ValueError("Every participant needs a distinct anonymous code.")
        responses = [row[f"q{i}"] for i in range(1, 11)]
        if any(value not in {"1","2","3","4","5"} for value in responses):
            raise ValueError(f"Complete all ten ratings for {code} using integers from 1 to 5.")
        results[code] = score([int(value) for value in responses])
        print(code, results[code])
    if len(results) < 3:
        raise ValueError("Collect at least three independent questionnaires.")
    print(f"Mean SUS = {mean(results.values()):.2f}, n = {len(results)}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
