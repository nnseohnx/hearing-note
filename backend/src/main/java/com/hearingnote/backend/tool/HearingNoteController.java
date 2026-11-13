package com.hearingnote.backend.tool;

import com.fasterxml.jackson.databind.JsonNode;
import com.hearingnote.backend.common.ApiException;
import com.hearingnote.backend.common.CommonResponse;
import com.hearingnote.backend.common.ErrorCode;
import com.hearingnote.backend.core.CoreClient;
import com.hearingnote.backend.core.CoreFile;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.regex.Pattern;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

/**
 * "들리는 강의노트" 도구의 주소 7개.
 *
 * <p>여기서는 계산을 하지 않는다. 요청이 올바른지 먼저 확인한 뒤 Core에 전달하고,
 * Core의 JSON을 바꾸지 않고 공통 응답의 data에 담아 돌려준다.
 * Core 주소는 Backend 주소의 앞부분을 /v1 로 바꾼 것과 같다.
 */
@RestController
@RequestMapping("/api/tools/hearing-note")
public class HearingNoteController {

    /** 변환 작업 번호: 숫자와 a~f로 된 10자 */
    private static final Pattern JOB = Pattern.compile("^[0-9a-f]{10}$");
    /** 차트 번호: 숫자 1~12자 */
    private static final Pattern DATASET_ID = Pattern.compile("^[0-9]{1,12}$");
    /** 결과 HTML을 내려받을 때의 파일 이름 */
    private static final String RESULT_FILE_NAME = "들리는강의노트_결과.html";

    private final CoreClient coreClient;

    public HearingNoteController(CoreClient coreClient) {
        this.coreClient = coreClient;
    }

    /** 지금 그림 설명에 쓰는 방식(AI 종류) */
    @GetMapping("/provider")
    public CommonResponse.Success<JsonNode> provider() {
        return CommonResponse.ok(coreClient.getJson("/v1/provider"));
    }

    /** PDF를 올려 표·그림·수식 설명 만들기 */
    @PostMapping("/convert")
    public CommonResponse.Success<JsonNode> convert(
            @RequestParam(name = "pdf", required = false) MultipartFile pdf,
            @RequestParam(name = "lecture", required = false) String lecture) {

        // 오래 걸리는 Core 호출 전에, 올바른 PDF인지 먼저 확인해서 바로 알려 준다.
        if (pdf == null || pdf.isEmpty()) {
            throw ApiException.of(ErrorCode.INVALID_REQUEST, "PDF 파일을 선택해 주세요.");
        }
        String filename = fileNameOnly(pdf.getOriginalFilename());
        if (!filename.toLowerCase(Locale.ROOT).endsWith(".pdf")) {
            throw ApiException.of(ErrorCode.INVALID_REQUEST, "PDF 파일(.pdf)만 올릴 수 있습니다.");
        }
        return CommonResponse.ok(coreClient.convert(pdf.getResource(), filename, lecture));
    }

    /** 변환 결과를 HTML 파일 하나로 내려받기 (공통 응답이 아니라 파일 그대로) */
    @GetMapping("/results/{job}/html")
    public ResponseEntity<byte[]> resultHtml(@PathVariable("job") String job) {
        requireJob(job);
        CoreFile file = coreClient.getFile("/v1/results/{job}/html", job);

        // 한글 파일 이름이 깨지지 않도록 UTF-8로 인코딩한 이름(filename*=UTF-8''...)을 붙인다.
        ContentDisposition attachment = ContentDisposition.attachment()
                .filename(RESULT_FILE_NAME, StandardCharsets.UTF_8)
                .build();
        return ResponseEntity.ok()
                .contentType(file.contentType())
                .header(HttpHeaders.CONTENT_DISPOSITION, attachment.toString())
                .body(file.bytes());
    }

    /** 차트 데이터(시범) 목록 */
    @GetMapping("/dataset")
    public CommonResponse.Success<JsonNode> datasetList() {
        return CommonResponse.ok(coreClient.getJson("/v1/dataset"));
    }

    /** 차트 하나의 정답 설명과 값 표 */
    @GetMapping("/dataset/{id}")
    public CommonResponse.Success<JsonNode> datasetDetail(@PathVariable("id") String id) {
        requireDatasetId(id);
        return CommonResponse.ok(coreClient.getJson("/v1/dataset/{id}", id));
    }

    /** 차트 원본 이미지 (공통 응답이 아니라 이미지 그대로) */
    @GetMapping("/dataset/{id}/image")
    public ResponseEntity<byte[]> datasetImage(@PathVariable("id") String id) {
        requireDatasetId(id);
        CoreFile file = coreClient.getFile("/v1/dataset/{id}/image", id);

        ResponseEntity.BodyBuilder response = ResponseEntity.ok().contentType(file.contentType());
        if (file.contentDisposition() != null) {
            response.header(HttpHeaders.CONTENT_DISPOSITION, file.contentDisposition());
        }
        return response.body(file.bytes());
    }

    /** AI가 차트를 보고 설명을 만들고 정답과 비교 */
    @PostMapping("/dataset/{id}/describe")
    public CommonResponse.Success<JsonNode> datasetDescribe(@PathVariable("id") String id) {
        requireDatasetId(id);
        return CommonResponse.ok(coreClient.postJson("/v1/dataset/{id}/describe", id));
    }

    private void requireJob(String job) {
        if (!JOB.matcher(job).matches()) {
            throw ApiException.of(ErrorCode.INVALID_REQUEST, "작업 번호의 형식이 올바르지 않습니다.");
        }
    }

    private void requireDatasetId(String id) {
        if (!DATASET_ID.matcher(id).matches()) {
            throw ApiException.of(ErrorCode.INVALID_REQUEST, "차트 번호의 형식이 올바르지 않습니다.");
        }
    }

    /** 일부 브라우저는 폴더 경로까지 보내므로, 마지막의 파일 이름만 남긴다. */
    private String fileNameOnly(String originalFilename) {
        if (originalFilename == null) {
            return "";
        }
        int lastSlash = Math.max(originalFilename.lastIndexOf('/'), originalFilename.lastIndexOf('\\'));
        return originalFilename.substring(lastSlash + 1).trim();
    }
}
