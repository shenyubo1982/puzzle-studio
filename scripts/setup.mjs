import { existsSync } from "node:fs";
import { spawnSync } from "node:child_process";
function run(cmd, args) {
  if (spawnSync(cmd, args, { stdio: "inherit" }).status !== 0) process.exit(1);
}
const check = [
  "-c",
  'import numpy, PIL; from PIL import features; assert features.check("webp")',
];
if (
  spawnSync(
    existsSync(".venv/bin/python") ? ".venv/bin/python" : "python3",
    check,
  ).status !== 0
) {
  run("python3", ["-m", "venv", ".venv"]);
  run(".venv/bin/python", ["-m", "pip", "install", "-r", "requirements.txt"]);
  run(".venv/bin/python", check);
}
