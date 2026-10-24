#!/bin/bash
# filter aicad output to the lines that matter
grep -v UV_NATIVE | grep -E "FAIL|error|^partial|^ok|^FAILED|warning|slowest|= " | grep -v " info " | cut -c1-${W:-300}
