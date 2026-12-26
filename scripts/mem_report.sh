#!/usr/bin/env bash
# Peak memory per container, and of all together, from `docker stats --format '{{.Name}} {{.MemUsage}}'` output.
#   bash scripts/mem_report.sh <file>
sed 's/\x1b\[[0-9;]*[A-Za-z]//g' "$1" | awk '
function mib(s) { v=s+0; if (s ~ /GiB/) v*=1024; else if (s ~ /KiB/) v/=1024; else if (s ~ /kB/) v/=1000; return v }
NF<2 { next }
$1 in cur { if (t>tot) tot=t; t=0; delete cur; n++ }
{ m=mib($2); cur[$1]=1; t+=m; if (m>peak[$1]) peak[$1]=m }
END { if (t>tot) tot=t; for (c in peak) printf "  peak %-26s %7.0f MiB\n", c, peak[c];
      printf "  peak of all services together %5.0f MiB (%d samples)\n", tot, n+1 }' | sort
