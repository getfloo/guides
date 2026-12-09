# Keep known answers outside an evaluation workspace

With Docker running, execute `bash separate-grader-fixtures/check.sh` from the repo root. A local, network-disabled task process receives one synthetic input file. The answer file is not mounted, and the grader outside the task checks its returned value. No hosted sandbox is tested.
