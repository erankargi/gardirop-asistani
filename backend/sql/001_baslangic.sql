CREATE TABLE kullanici (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    eposta      text NOT NULL UNIQUE CHECK (eposta = lower(eposta)),
    sifre_hash  text NOT NULL,
    olusturuldu timestamptz NOT NULL DEFAULT now()
);

-- Tarayıcıdaki anahtarın kendisi değil özeti tutulur; tablo sızsa bile oturum açılamaz.
CREATE TABLE oturum (
    anahtar_ozeti text PRIMARY KEY,
    kullanici_id  bigint NOT NULL REFERENCES kullanici ON DELETE CASCADE,
    bitis         timestamptz NOT NULL
);
CREATE INDEX ON oturum (kullanici_id);

CREATE TABLE parca (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kullanici_id bigint NOT NULL REFERENCES kullanici ON DELETE CASCADE,
    tur          text NOT NULL,
    renkler      text[] NOT NULL CHECK (cardinality(renkler) BETWEEN 1 AND 2),
    mevsimler    text[] NOT NULL CHECK (cardinality(mevsimler) >= 1),
    tarzlar      text[] NOT NULL CHECK (cardinality(tarzlar) >= 1),
    olusturuldu  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON parca (kullanici_id, tur);

CREATE TABLE fotograf (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kullanici_id bigint NOT NULL REFERENCES kullanici ON DELETE CASCADE,
    dosya        text NOT NULL UNIQUE,
    kaynak       text NOT NULL CHECK (kaynak IN ('ayna', 'galeri', 'ekran')),
    tanima       jsonb,                             -- Gemini'nin önerisi; aynı fotoğraf ikinci kez sorulmaz
    onaylandi    boolean NOT NULL DEFAULT false,
    olusturuldu  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON fotograf (kullanici_id) WHERE NOT onaylandi;

CREATE TABLE parca_fotograf (
    parca_id    bigint NOT NULL REFERENCES parca ON DELETE CASCADE,
    fotograf_id bigint NOT NULL REFERENCES fotograf ON DELETE CASCADE,
    PRIMARY KEY (parca_id, fotograf_id)
);
CREATE INDEX ON parca_fotograf (fotograf_id);

-- Listede gösterilecek fotoğraf: önce parçanın en az kalabalık göründüğü, eşitse en yenisi.
-- Böylece ayna fotoğrafındaki pantolonun kapağı ceket olmaz.
CREATE VIEW parca_kapak AS
SELECT DISTINCT ON (pf.parca_id) pf.parca_id, pf.fotograf_id
FROM parca_fotograf pf
JOIN (SELECT fotograf_id, count(*) AS parca_sayisi FROM parca_fotograf GROUP BY fotograf_id) k USING (fotograf_id)
ORDER BY pf.parca_id, k.parca_sayisi, pf.fotograf_id DESC;

-- Aynı parça aynı gün iki fotoğrafta görünse de bir kez giyilmiş sayılır.
CREATE TABLE giyme (
    parca_id bigint NOT NULL REFERENCES parca ON DELETE CASCADE,
    gun      date NOT NULL,
    PRIMARY KEY (parca_id, gun)
);

CREATE TABLE model_istegi (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kullanici_id bigint NOT NULL REFERENCES kullanici ON DELETE CASCADE,
    fotograf_id  bigint REFERENCES fotograf ON DELETE SET NULL,
    model        text NOT NULL,
    sure_ms      integer NOT NULL,
    hata         text,
    duzeltildi   boolean,                           -- onaydan sonra dolar
    olusturuldu  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON model_istegi (fotograf_id);
