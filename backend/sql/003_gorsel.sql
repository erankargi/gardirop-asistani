-- Gemini'nin gösterdiği kıyafet yerleri. Doluysa fotoğraf için bir daha sorulmaz; kesimler fotoğrafın yanında durur.
ALTER TABLE fotograf ADD COLUMN yerler jsonb;

ALTER TABLE model_istegi DROP CONSTRAINT model_istegi_amac_check;
ALTER TABLE model_istegi ADD CONSTRAINT model_istegi_amac_check CHECK (amac IN ('tanima', 'kombin', 'yer'));
