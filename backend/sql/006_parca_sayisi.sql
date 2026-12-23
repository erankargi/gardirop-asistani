-- Kombin kaç parçayla kuruldu? Parça sonradan silinirse kombinin eksik kaldığı buradan anlaşılır. Eskilerde boş.
ALTER TABLE kombin ADD COLUMN parca_sayisi integer;
