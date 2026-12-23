#!/bin/bash
# Kıyafeti fotoğraftan kesen modeli bir kez indirir (SAM 2.1 tiny, Meta, Apache 2.0, 33 MB). Bilgisayarda çalışır.
# Sürüm sabittir ve inen dosyanın özeti tutmazsa kullanılmaz.
cd "$(dirname "$0")/.." || exit 1
KLASOR=${MODEL_KLASORU:-backend/veri/model}
ADRES=https://huggingface.co/onnx-community/sam2.1-hiera-tiny-ONNX/resolve/b9034919d2d898944252ac8984061e0efa48ed21/onnx
mkdir -p "$KLASOR"
tamam() { echo "$1  $2" | shasum -a 256 -c --status 2> /dev/null; }
indir() {
  [ -f "$KLASOR/$2" ] && return  # yalnızca özeti tutan dosya bu adı alır
  echo "Kesme modeli iniyor: $2"
  curl -fsSL --retry 2 -o "$KLASOR/$2.yarim" "$ADRES/$2" && tamam "$1" "$KLASOR/$2.yarim" \
    && mv "$KLASOR/$2.yarim" "$KLASOR/$2" || { rm -f "$KLASOR/$2.yarim"; return 1; }
}
indir 0ff3ee0406764a4c5e8f05c1b5d59de4ec292c7c2a13d64f08a7d37a2d9f697b prompt_encoder_mask_decoder_q4f16.onnx &&
indir 8b204a80f601cf580f81ede775a096ecbb0c25f3d49ea592b6364ac7d67cc3d0 prompt_encoder_mask_decoder_q4f16.onnx_data &&
indir 48c3dc2795f70c855fc35061b9f49431d50762c00af8c644380781f2a20eb187 vision_encoder_q4f16.onnx_data &&
indir c4092f4c02a369a94b65718ba9fd274c0dc8923e4fa10e55bc908633d4a4a794 vision_encoder_q4f16.onnx
