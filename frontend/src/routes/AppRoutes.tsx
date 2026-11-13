import { Navigate, Route, Routes, useParams } from "react-router-dom";
import { Layout } from "../components/Layout";
import { DatasetItemPage } from "../pages/DatasetItemPage";
import { DatasetListPage } from "../pages/DatasetListPage";
import { NotFoundPage } from "../pages/NotFoundPage";
import { ResultPage } from "../pages/ResultPage";
import { UploadPage } from "../pages/UploadPage";
import { paths } from "./paths";

/** 주소의 :id를 꺼내 차트 화면에 넘긴다. */
function DatasetItemRoute() {
  const { id = "" } = useParams();
  // key={id}: 이전·다음 차트로 넘어가면 화면을 처음부터 새로 만들어, 앞 차트의 내용이 남지 않게 한다
  return <DatasetItemPage key={id} id={id} />;
}

/** 주소와 화면을 짝지어 준다. 모든 화면은 Layout(위쪽 설정 줄 + 본문) 안에 그려진다. */
export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        {/* 맨 위 주소("/")로 들어오면 이 도구의 첫 화면으로 보낸다 */}
        {paths.upload !== "/" && (
          <Route path="/" element={<Navigate to={paths.upload} replace />} />
        )}
        <Route path={paths.upload} element={<UploadPage />} />
        <Route path={paths.result} element={<ResultPage />} />
        <Route path={paths.dataset} element={<DatasetListPage />} />
        <Route path={paths.datasetItemPattern} element={<DatasetItemRoute />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
