#!/bin/bash

# usage: ./load_tweets_parallel.sh <db_url> <data_dir>

files=$(find "$2"/*)

time echo "$files" | parallel python3 -u load_tweets_batch.py --db="$1" --inputs {}
