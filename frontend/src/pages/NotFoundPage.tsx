import { Link } from "react-router-dom";
import { PageHeading } from "../components/PageHeading";
import { paths } from "../routes/paths";

/** 없는 주소로 들어왔을 때 보여 주는 화면 */
export function NotFoundPage() {
  return (
    <>
      <PageHeading title="페이지를 찾을 수 없습니다 - 들리는 강의노트">
        페이지를 찾을 수 없습니다
      </PageHeading>
      <p className="lead">주소가 바뀌었거나 잘못 입력되었을 수 있습니다.</p>
      <p>
        <Link to={paths.upload}>PDF 변환 화면으로 가기</Link>
      </p>
    </>
  );
}
