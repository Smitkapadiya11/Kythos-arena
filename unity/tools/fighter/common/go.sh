#!/bin/bash
# go.sh <name> <steps> <picture sets>: refine the plain build and take pictures (sheets side by side: old above, new below)
D=C:/Users/you/Documents/KythosArena/unity; python -W ignore $D/tools/fighter/common/refine.py $1 $2 2>&1 | grep -v Warn | tail -12; [ -n "$3" ] && bash $D/tools/fighter/common/show.sh $1 - $3
