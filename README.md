# FASHION INSIGHT

의류 판매·재고 데이터 분석 대시보드 (Streamlit · Pandas · Plotly)

> **데이터 안내** 상품코드·상품명은 솔리드옴므 26FW 상품 목록을 참고했으며, 판매량·재고·할인율·가격·원가는 모두 프로젝트용 **가상 데이터**입니다. 실제 매장의 실적이 아닙니다.

## 파일 구조
```
fashion-insight/
├── app.py                  # 메인 앱 (사이드바 필터 + 5개 탭)
├── modules/
│   ├── data_loader.py      # CSV 로딩·검증·정제·product_code 기준 결합
│   ├── analysis.py         # 매출/재고/회전율/보충 권장/자동 인사이트
│   ├── charts.py           # Plotly 차트 (화이트·블랙·그레이)
│   └── ui.py               # CSS, KPI 카드, 다운로드 버튼
├── .streamlit/config.toml  # 테마
├── products.csv · sales.csv · inventory.csv
├── requirements.txt
└── README.md
```

## 실행
```bash
pip install -r requirements.txt
streamlit run app.py
```
배포: https://share.streamlit.io 에서 이 저장소, 메인 파일 `app.py` 선택.

## 기능
| 탭 | 내용 |
|---|---|
| 대시보드 | 총매출·판매수량·상품 종류·재고 KPI, 일별/월별 추이, 카테고리 비중, 매출 vs 재고 비중 |
| 판매 분석 | 판매량·매출 TOP 10, 카테고리 비교, 할인율-판매량 관계, 판매 부진 상품, 날짜별 매출 검색 |
| 재고 분석 | 재고 현황, 부족 알림(+보충 권장 수량), 색상·사이즈별, 과잉 재고, 재고 회전율 |
| 상품 검색 | 상품명·코드 검색, 카테고리·색상·사이즈 필터, 상품 카탈로그 카드, 공식 이미지·상품 페이지 연동 슬롯, 상품 상세 |
| 인사이트 & 추천 | 자동 해석 문장, 판매량×재고 4분면 추천, 우선 보충 목록, CSV 다운로드 |

## 상품 이미지 연결
- `products.csv`의 `official_image_url`, `official_product_url`, `image_source` 컬럼을 사용합니다.
- `official_image_url`에는 공식 온라인 스토어에서 확인한 이미지의 HTTPS 주소만 입력합니다.
- `official_product_url`에는 `solidhomme.com` 또는 하위 도메인의 정확한 상품 페이지 주소만 입력합니다.
- 공식 이미지가 확인되지 않은 상품은 임의 이미지 대신 이미지 대기 플레이스홀더를 표시합니다.
- 현재 저장소의 상품 이미지 URL은 검증 전이므로 비어 있습니다. 공식 이미지가 실제로 확인된 뒤 상품별로 입력해야 합니다.

## 계산 기준
- 판매 금액 = `sales_amount_krw`, 현재 재고 = `inventory.csv`의 `stock_qty`
- 재고 부족 = `stock_qty <= reorder_level`
- 재고 회전율 = 기간 판매량 ÷ ((기초재고 + 현재고) / 2)
- 재고소진일수 = 현재고 ÷ (기간 판매량 ÷ 분석 일수)
- 권장 보충 수량 = ⌈일평균 판매량 × 목표 일수⌉ + 재주문 기준 − 현재고
- 재고 분석은 전체 기간 기준이며 판매 기간 필터와 무관합니다.
