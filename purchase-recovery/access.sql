CREATE TABLE buyers(id int PRIMARY KEY);
CREATE TABLE access_grants(
    buyer int REFERENCES buyers, source text, edition text, active boolean NOT NULL,
    PRIMARY KEY (buyer, source, edition)
);
INSERT INTO buyers VALUES (7),(8);
INSERT INTO access_grants VALUES (7,'order','book',true),(7,'membership','book',true),
                                 (8,'order','book',true);

-- Every change to this buyer's grants must take the same parent lock first.
CREATE FUNCTION revoke_source(int,text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    PERFORM FROM buyers WHERE id=$1 FOR UPDATE;
    UPDATE access_grants SET active=false WHERE buyer=$1 AND source=$2;
END $$;

-- Separate statements under READ COMMITTED. The second sees grants committed
-- while the first waited. Pass the buyer from the authenticated session.
CREATE FUNCTION may_read(int,text) RETURNS boolean LANGUAGE plpgsql VOLATILE AS $$
BEGIN
    PERFORM FROM buyers WHERE id=$1 FOR SHARE;
    RETURN EXISTS (SELECT FROM access_grants WHERE buyer=$1 AND edition=$2 AND active);
END $$;
