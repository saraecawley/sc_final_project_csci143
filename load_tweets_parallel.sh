#!/bin/bash

# usage: ./load_tweets_parallel.sh <db_url> <data_dir>

files=$(find "$2"/*)

time echo "$files" | parallel python3 -u load_tweets_batch.py --db="$1" --inputs {}

psql "$1" -c "INSERT INTO words SELECT word, ndoc FROM ts_stat(\$\$SELECT to_tsvector('simple', text) FROM tweets\$\$) WHERE ndoc >=5 ON CONFLICT DO NOTHING"
