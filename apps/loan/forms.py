# apps/loan/forms.py
from flask_wtf import FlaskForm
from wtforms import FieldList, FormField, StringField, SubmitField, IntegerField, SelectField, FileField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, ValidationError
from flask_wtf.file import FileRequired, FileAllowed

# =================================================================
# 1. User/Customer Forms
# =================================================================

# --- FamilyMemberForm 추가 ---
class FamilyMemberForm(FlaskForm):
    # base_dt, cust_id는 뷰 함수에서 자동으로 처리하므로 폼에 포함하지 않습니다.
    family_cust_id = StringField('가족 구성원 ID', validators=[DataRequired()], description="각 구성원을 식별하는 고유 ID")
    living_together = SelectField('동거 여부', choices=[('Yes', '예'), ('No', '아니오')], validators=[DataRequired()])
    # 실제 프로젝트에서는 family_cust_id 대신 relationship, name 등을 받습니다.
    # 

# --- CustInfoForm 수정 (FieldList 추가) ---
class CustInfoForm(FlaskForm):
    # 기존 필드
    gender = SelectField('성별', choices=[('Male', '남성'), ('Female', '여성')], validators=[DataRequired()])
    married = SelectField('결혼 여부', choices=[('Yes', '기혼'), ('No', '미혼')], validators=[DataRequired()])
    education = SelectField('교육 수준', choices=[('Graduate', '대학원/졸업'), ('Not Graduate', '미졸업')], validators=[DataRequired()])
    self_employed = SelectField('자영업 여부', choices=[('Yes', '예'), ('No', '아니오')], validators=[DataRequired()])
    
    # FamilyInfo 관리를 위한 FieldList 추가
    # min_entries=0는 가족이 없을 수도 있음을 의미하며, 기본적으로 비어 있습니다.
    family_members = FieldList(
        FormField(FamilyMemberForm), 
        min_entries=0,
        label='가족 구성원 목록'
    )
    submit = SubmitField('프로필 저장 및 업데이트')

class LoanApplyForm(FlaskForm):
    """대출 신청 정보 (LoanApplicantInfo) 입력 폼"""
    applicant_income = IntegerField('신청인 수입 (KRW)', validators=[DataRequired(), NumberRange(min=1000000)], description="연간 수입을 입력하세요.")
    coapplicant_income = IntegerField('공동 신청인 수입 (KRW)', default=0, validators=[Optional(), NumberRange(min=0)])
    loan_amount = IntegerField('신청 대출 금액 (KRW)', validators=[DataRequired(), NumberRange(min=100000)], description="원하는 대출 금액을 입력하세요.")
    loan_amount_term = IntegerField('대출 기간 (개월)', validators=[DataRequired(), NumberRange(min=12, max=360)])
    credit_history = SelectField('신용 기록 상태', choices=[(1.00, '양호 (1.00)'), (0.00, '불량 (0.00)')], validators=[DataRequired()])
    property_area = SelectField('주거 지역', choices=[('Urban', '도시'), ('Rural', '교외'), ('Semiurban', '준도시')], validators=[DataRequired()])
    submit = SubmitField('대출 신청하기')

# =================================================================
# 2. Expert Forms
# =================================================================

class LoanReviewForm(FlaskForm):
    """전문가 대출 심사 (LoanApplicantInfo 상태 변경) 폼"""
    loan_status = SelectField('심사 결과', 
                              choices=[('심사중', '심사중'), ('승인', '승인'), ('거절', '거절')], 
                              validators=[DataRequired()])
    expert_notes = TextAreaField('심사 의견', validators=[Optional()])
    submit = SubmitField('심사 결과 반영')

class DefaultAccountForm(FlaskForm):
    """연체 계좌 (LoanDefaultAccount) 등록 폼"""
    loan_account_id = StringField('대출 계좌 ID', validators=[DataRequired(), Length(max=12)])
    loan_default = SelectField('연체 여부', choices=[('Yes', '연체'), ('No', '정상')], validators=[DataRequired()])
    submit = SubmitField('계좌 상태 등록')

# =================================================================
# 3. MLOps Forms
# =================================================================

class MLDataUploadForm(FlaskForm):
    """ML 학습 데이터 (IneligibleLoanModelFeaturesTarget) 일괄 업로드 폼"""
    data_file = FileField('학습 데이터 파일 (.csv)', validators=[FileRequired(), FileAllowed(['csv'], 'CSV 파일만 업로드 가능합니다.')])
    base_ym = StringField('기준 연월 (YYYYMM)', validators=[DataRequired(), Length(min=6, max=6)])
    submit = SubmitField('데이터 업로드 및 검증')

class ModelVersionForm(FlaskForm):
    """모델 버전 관리 및 재학습 트리거 폼"""
    version_tag = StringField('모델 버전 태그', validators=[DataRequired(), Length(max=20)], description="예: v1.1.0")
    description = TextAreaField('모델 변경 사항', validators=[DataRequired()])
    # 실제 training.py를 호출하는 버튼
    train_trigger = SubmitField('새 모델 학습 시작')
    # model_registry.py를 업데이트하는 버튼
    deploy_trigger = SubmitField('현재 모델 프로덕션 배포')
