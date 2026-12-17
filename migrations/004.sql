CREATE TABLE sessions(owner text,level int,id uuid,summary text default '',history text default '[]',primary key(owner,level,id));
