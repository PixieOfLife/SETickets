from io import BytesIO

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import qrcode

app = FastAPI()


class QRRequest(BaseModel):
    data: str = Field(..., min_length=1)


@app.post("/genqr/")
def generate_qr(request: QRRequest):
    try:
        # set the package settign but i want high error correctign so f u server thats gonna render it
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=10,
            border=4,
        )
        # add out seeded key as the data
        qr.add_data(request.data)
        qr.make(fit=True)

        qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")


        #img buffer is needed to stream the img
        img_buffer = BytesIO()
        qr_img.save(img_buffer, format="PNG")
        img_buffer.seek(0)

        return StreamingResponse(img_buffer, media_type="image/png")

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating QR code: {str(e)}")
