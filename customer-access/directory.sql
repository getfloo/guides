CREATE TABLE people(team int, id int, label text NOT NULL, PRIMARY KEY(team,id));
INSERT INTO people VALUES (1,1,'Zara'),(1,2,'Åke'),(1,3,'Åke'),(2,4,'Ada');
CREATE TABLE members(team int, reader int, epoch int, active boolean, PRIMARY KEY(team,reader));
INSERT INTO members VALUES(1,7,1,true),(1,8,1,true),(2,7,1,true);
CREATE TABLE pages(
    token int, team int, reader int, epoch int, locale text, expires int,
    pos bigint, id int, label text, PRIMARY KEY(token,pos)
);

-- The app allocates a new token. Each team is one complete directory.
-- Test time is in minutes. Use the server clock and verified identity.
CREATE FUNCTION freeze(int,int,int,text,int) RETURNS void LANGUAGE sql AS $$
    INSERT INTO pages
    SELECT $1,m.team,m.reader,m.epoch,$4,$5+10,
           row_number() OVER (ORDER BY
               CASE WHEN $4='sv' THEN p.label END COLLATE "sv-x-icu",
               CASE WHEN $4='de' THEN p.label END COLLATE "de-x-icu",p.id),p.id,p.label
    FROM members m JOIN people p USING(team)
    WHERE m.team=$2 AND m.reader=$3 AND m.active AND $4 IN ('sv','de');
$$;

CREATE FUNCTION page(int,int,int,text,int,int) RETURNS TABLE(employee int, name text)
LANGUAGE sql AS $$
    SELECT p.id,p.label FROM pages p JOIN members m USING(team,reader)
    WHERE p.token=$1 AND p.team=$2 AND p.reader=$3 AND p.locale=$4
      AND m.active AND p.epoch=m.epoch AND p.expires>$5 AND p.pos>$6
    ORDER BY p.pos LIMIT 2;
$$;
