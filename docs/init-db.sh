#!/bin/sh
# Peran aplikasi sengaja bukan superuser, karena superuser melewati Row Level Security.
set -e
psql -v ON_ERROR_STOP=1 -v pw="$APP_PASSWORD" -U postgres <<'SQL'
create role hoaxguard login password :'pw';
create database hoaxguard owner hoaxguard;
\c hoaxguard
create extension if not exists vector;
SQL
