-- "Bunu alayım mı?" diye sorulan fotoğraf: dolapta ve onay bekleyenlerde görünmez, yenisi sorulunca silinir.
ALTER TABLE fotograf ADD COLUMN aday boolean NOT NULL DEFAULT false;
