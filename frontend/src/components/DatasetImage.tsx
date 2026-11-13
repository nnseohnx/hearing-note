import { useEffect, useState } from "react";
import { fetchDatasetImage } from "../api/hearingNote";

interface DatasetImageProps {
  id: string;
  /** 이미지 대신 읽어 줄 글 */
  alt: string;
}

/**
 * 차트 원본 이미지 (접어 둔 상태로 시작).
 * 요청에 로그인 토큰이 필요할 수 있어서 <img src="주소"> 대신 axios로 받은 뒤
 * 브라우저 안의 임시 주소(object URL)로 보여 준다.
 */
export function DatasetImage({ id, alt }: DatasetImageProps) {
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let alive = true; // 화면을 떠난 뒤에 도착한 응답은 버리기 위한 표시
    let objectUrl: string | null = null;

    fetchDatasetImage(id)
      .then((blob) => {
        if (!alive) return;
        objectUrl = URL.createObjectURL(blob);
        setImageUrl(objectUrl);
      })
      .catch(() => {
        if (alive) setFailed(true);
      });

    return () => {
      alive = false;
      // 임시 주소는 직접 지워야 메모리가 돌아온다
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [id]);

  return (
    <details className="img-box">
      <summary>차트 원본 이미지 보기 (저시력 사용자용)</summary>
      {imageUrl && <img src={imageUrl} alt={alt} />}
      {!imageUrl && !failed && <p className="help">이미지를 불러오는 중입니다.</p>}
      {failed && <p className="help">이미지를 불러오지 못했습니다. 내용은 아래 설명과 값 표에 있습니다.</p>}
    </details>
  );
}
