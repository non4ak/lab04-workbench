import csv
import json
from pathlib import Path
from statistics import mean

from eval.sus import score


def main() -> None:
    tasks: list[list[str]] = []
    ratings: list[list[str]] = []
    for code in ("R1", "R2", "R3"):
        response = json.loads(Path(f"eval/{code}.json").read_text(encoding="utf-8"))
        answers = response["answers"]
        if response["code"] != code or len(response["measures"]) != 3:
            raise ValueError(f"Check participant and task count in {code}.json")
        score([int(value) for value in answers])
        ratings.append([code, *answers])
        for item, task in zip(response["measures"], ["UC1","UC2","UC4"], strict=True):
            participant, use_case, seconds, completed, errors, help_count, comment = item
            if (participant != code or use_case != task or not 0 < float(seconds) < 86400
                or completed not in ["Yes","No"] or min(int(errors),int(help_count)) < 0):
                raise ValueError(f"Check {task} for {code}")
            safe = "'" + comment if comment.lstrip().startswith(("=","+","-","@")) else comment
            tasks.append([code, task, seconds, completed, errors, help_count, safe])
    for name, rows in [("sus_responses", ratings), ("tasks", tasks)]:
        path = Path(f"eval/{name}.csv")
        if name == "tasks":
            header = ["respondent", "task", "seconds", "completed", "errors", "help", "comment"]
        else:
            header = ["respondent", *[f"q{i}" for i in range(1, 11)]]
        with path.open("w", encoding="utf-8", newline="") as file:
            csv.writer(file).writerows([header, *rows])
    for task in ["UC1","UC2","UC4"]:
        times = [float(row[2]) for row in tasks if row[1] == task and row[3] == "Yes"]
        print(task, len(times), "completed. Mean seconds", round(mean(times), 1) if times else "N/A")


if __name__ == "__main__":
    main()
