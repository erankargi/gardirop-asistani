-- Yıkamadaki parça: dolapta durur, kombinde önerilmez.
ALTER TABLE parca ADD COLUMN kirli boolean NOT NULL DEFAULT false;
