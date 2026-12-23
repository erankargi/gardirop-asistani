CREATE TABLE kombin (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kullanici_id bigint NOT NULL REFERENCES kullanici ON DELETE CASCADE,
    gun          date NOT NULL,
    yer          text NOT NULL,
    hava         text NOT NULL CHECK (hava IN ('sıcak', 'ılık', 'soğuk')),
    derece       integer,                           -- havayı kullanıcı seçtiyse boş
    neden        text NOT NULL,
    notlar       text[] NOT NULL DEFAULT '{}',
    durum        text CHECK (durum IN ('giyildi', 'istemedi')),
    olusturuldu  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON kombin (kullanici_id, gun);

CREATE TABLE kombin_parca (
    kombin_id bigint NOT NULL REFERENCES kombin ON DELETE CASCADE,
    parca_id  bigint NOT NULL REFERENCES parca ON DELETE CASCADE,
    PRIMARY KEY (kombin_id, parca_id)
);
CREATE INDEX ON kombin_parca (parca_id);

-- "Bunu giyiyorum" geri alınınca yalnızca onun yazdığı kayıt silinsin. Boşsa kayıt ayna fotoğrafından geldi.
ALTER TABLE giyme ADD COLUMN kombin_id bigint REFERENCES kombin ON DELETE SET NULL;
CREATE INDEX ON giyme (kombin_id);

ALTER TABLE model_istegi ADD COLUMN amac text NOT NULL DEFAULT 'tanima' CHECK (amac IN ('tanima', 'kombin'));
