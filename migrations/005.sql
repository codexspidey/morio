CREATE TABLE audit(id uuid primary key,owner text,level int,tool text,args text,status text,created timestamptz default now(),approved timestamptz);
CREATE TABLE mock_actions(id uuid primary key references audit,owner text,tool text,args text);
