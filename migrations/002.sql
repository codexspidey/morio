CREATE TABLE documents(path text primary key,digest text not null);
CREATE TABLE chunks(id bigserial primary key,path text references documents on delete cascade,department text,access_level int not null check(access_level between 1 and 4),version text,body text,embedding vector(1536));
