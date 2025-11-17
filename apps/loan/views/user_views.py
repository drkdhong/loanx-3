# apps/loan/views/user_views.py
from functools import wraps # 이 부분을 파일 상단에 추가해야 합니다.
from flask import render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from sqlalchemy.exc import IntegrityError
from datetime import datetime
import uuid
import pandas as pd
from .. import loan # __init__.py에서 정의한 'loan' Blueprint를 임포트
from ..dbmodels import CustInfo, FamilyInfo, LoanApplicantInfo, LoanResult
from ..forms import CustInfoForm, FamilyMemberForm, LoanApplyForm
from apps.extensions import db
from apps.dbmodels import User
from apps.decorators import user_required

# 사용자 역할 확인 유틸리티 (User 모델에 is_user() 메서드가 있다고 가정)
def role_required(role_name):
    def decorator(func):
        # functools.wraps를 사용하여 래퍼 함수가 원본 함수의 메타데이터(이름, 모듈, 독스트링 등)를 상속받게 합니다.
        @wraps(func) # <--- 이 데코레이터를 추가합니다.
        @login_required
        def wrapper(*args, **kwargs):
            if current_user.user_type != role_name:
                flash("접근 권한이 없습니다.", "danger")
                return redirect(url_for('loan.user_dashboard')) # 기본 대시보드로 리다이렉트
            return func(*args, **kwargs)
        return wrapper
    return decorator

@loan.route('/dashboard', methods=['GET'])
@login_required
@user_required
#@role_required('USER')
def user_dashboard():
    """고객 대시보드: 자신의 정보와 신청 내역 요약"""
    cust_id = current_user.id
    
    # 1. 페이지네이션 변수 설정 (request 모듈이 상단에 임포트 되어 있어야 합니다)
    page = request.args.get('page', 1, type=int)
    PER_PAGE = 10 # 한 페이지에 표시할 항목 수 (필요에 따라 변경)
    
    # 최근 CustInfo 로드 (가장 최신 base_dt 기준)
    profile = CustInfo.query.filter_by(cust_id=cust_id).order_by(CustInfo.base_dt.desc()).first()
    
    # 2. 신청 내역을 paginate() 객체로 로드
    applications = (
        LoanApplicantInfo.query
        .filter_by(cust_id=cust_id)
        .order_by(LoanApplicantInfo.applicant_date.desc())
        .paginate(page=page, per_page=PER_PAGE, error_out=False) # <--- **이것이 핵심 수정입니다.**
    )
    
    # 3. 신청 건별 예측 결과 매핑: applications.items 사용
    results = {}
    for app in applications.items: # <--- .items 속성을 사용하여 실제 데이터 목록에 접근
        result = LoanResult.query.filter_by(applicant_id=app.applicant_id).first()
        results[app.applicant_id] = result.predicted_class if result else '예측 미실행'
        
    return render_template('loan/user/dashboard.html', 
                           profile=profile, 
                           applications=applications, # applications는 이제 Pagination 객체
                           results=results)

@loan.route('/profile/edit', methods=['GET', 'POST'])
@login_required
@user_required
def profile_edit():
    """고객 기본 정보 (CustInfo, FamilyInfo) 생성 및 수정"""
    form = CustInfoForm()
    cust_id = current_user.id
    current_date = datetime.now().date()
    
    # 기존 정보 로드
    latest_profile = CustInfo.query.filter_by(cust_id=cust_id).order_by(CustInfo.base_dt.desc()).first()
    
    # 기존 FamilyInfo 로드
    if latest_profile:
        existing_family_members = FamilyInfo.query.filter_by(cust_id=cust_id, base_dt=latest_profile.base_dt).all()
    else:
        existing_family_members = []
    
    if form.validate_on_submit():
        try:
            # 1. CustInfo 업데이트 (새로운 base_dt로 생성)
            new_profile = CustInfo(
                base_dt=current_date,
                cust_id=cust_id,
                gender=form.gender.data,
                married=form.married.data,
                education=form.education.data,
                self_employed=form.self_employed.data
            )
            db.session.add(new_profile)
            
            # 2. FamilyInfo 업데이트 (기존 데이터 삭제 후 새로운 base_dt로 추가)
            # FamilyInfo는 CustInfo의 base_dt를 복합키로 참조하므로,
            # 새로운 base_dt를 가진 CustInfo가 생성되면 새로운 FamilyInfo도 생성됩니다.
            
            # 이전 base_dt의 FamilyInfo는 유지되며, 새로운 base_dt에 해당하는
            # FamilyInfo 레코드만 현재 폼 데이터로 생성됩니다.
            
            for member_data in form.family_members.data:
                new_family_member = FamilyInfo(
                    base_dt=current_date,              # 새로 생성된 base_dt 사용
                    cust_id=cust_id,
                    family_cust_id=member_data['family_cust_id'],
                    living_together=member_data['living_together']
                )
                db.session.add(new_family_member)
            
            db.session.commit()
            flash("프로필 및 가족 정보가 성공적으로 업데이트되었습니다.", "success")
            return redirect(url_for('loan.user_dashboard'))
        
        except IntegrityError:
            db.session.rollback()
            flash("프로필 정보 업데이트 중 오류가 발생했습니다. (Integrity Error)", "danger")
        except Exception as e:
            db.session.rollback()
            flash(f"알 수 없는 오류가 발생했습니다: {e}", "danger")
    
    elif request.method == 'GET':
        if latest_profile:
            # 폼에 기존 CustInfo 데이터 채우기
            form.gender.data = latest_profile.gender
            form.married.data = latest_profile.married
            form.education.data = latest_profile.education
            form.self_employed.data = latest_profile.self_employed
            
            # 폼에 기존 FamilyInfo 데이터 채우기 (READ)
            # FieldList는 폼 데이터를 직접 채워야 합니다.
            for member in existing_family_members:
                # FieldList에 새로운 FamilyMemberForm을 추가하고 데이터를 채웁니다.
                member_form = FamilyMemberForm()
                member_form.family_cust_id.data = member.family_cust_id
                member_form.living_together.data = member.living_together
                form.family_members.append_entry(member_form) # FieldList에 항목 추가
                
        # 기본적으로 FieldList가 비어있으면 빈 입력 필드 하나를 추가합니다.
        if not form.family_members.entries:
             form.family_members.append_entry()
            
    # GET 요청 또는 폼 유효성 검사 실패 시 렌더링
    return render_template('loan/user/profile_edit.html', 
                           form=form, 
                           family_members=existing_family_members) # 템플릿 호환성을 위해 기존 변수 유지

@loan.route('/apply', methods=['GET', 'POST'])
@login_required
@user_required
def loan_apply():
    """대출 신청 (LoanApplicantInfo) 생성"""
    form = LoanApplyForm()
    cust_id = current_user.id # 현재 사용자 ID를 가져옴
    
    # 1. 고객의 최신 프로필 정보 (CustInfo) 확인
    # 가장 최신 base_dt 기준으로 CustInfo가 존재하는지 확인
    profile = CustInfo.query.filter_by(cust_id=cust_id).order_by(CustInfo.base_dt.desc()).first()
    
    # 2. 프로필 정보가 없을 경우 처리
    if not profile:
        flash("⚠️ 대출 신청을 위해 기본 프로필 정보 입력이 필요합니다.", "warning")
        # 프로필 정보를 입력/수정하는 페이지로 리디렉션
        return redirect(url_for('loan.profile_edit')) 
    
    # 3. 프로필 정보가 있을 경우, 정상적으로 신청 로직 진행
    if form.validate_on_submit():
        try:
            # 신청 ID 생성 (간단한 UUID 기반)
            new_applicant_id = 'A-' + str(uuid.uuid4())[:8].upper()
            
            new_application = LoanApplicantInfo(
                applicant_id=new_applicant_id,
                cust_id=cust_id, # 현재 사용자의 ID 사용
                applicant_income=form.applicant_income.data,
                coapplicant_income=form.coapplicant_income.data,
                loan_amount=form.loan_amount.data,
                loan_amount_term=form.loan_amount_term.data,
                credit_history=form.credit_history.data,
                property_area=form.property_area.data,
                loan_status='심사대기'
            )
            db.session.add(new_application)
            db.session.commit()
            
            # NOTE: 여기서 예측 API 호출 로직이 있다면 추가합니다.
            
            flash("대출 신청이 성공적으로 접수되었습니다. 심사를 기다려주세요.", "success")
            return redirect(url_for('loan.user_dashboard'))
        except Exception as e:
            db.session.rollback()
            flash(f"대출 신청 중 오류가 발생했습니다: {e}", "danger")
            
    # GET 요청이거나 폼 유효성 검사 실패 시
    return render_template('loan/user/loan_apply.html', form=form)
@loan.route('/application/<applicant_id>', methods=['GET'])
@login_required
@user_required
def application_detail(applicant_id):
    """
    사용자용 대출 신청 상세 정보 페이지
    대시보드에서 '상세' 버튼을 클릭했을 때 연결되는 엔드포인트입니다.
    """
    cust_id = current_user.id
    
    # 1. 해당 applicant_id를 가진 신청 정보 로드 (없으면 404)
    application = LoanApplicantInfo.query.get_or_404(applicant_id)
    
    # 2. 보안 검사: 현재 로그인된 사용자의 신청인지 확인
    if application.cust_id != cust_id:
        flash("접근 권한이 없는 대출 신청 내역입니다.", "danger")
        return redirect(url_for('loan.user_dashboard'))
    
    # 3. 신청자의 최신 고객 프로필 정보 (CustInfo) 로드
    # 현재 신청 시점의 프로필이 아닌, 가장 최신 프로필을 보여줍니다.
    profile = CustInfo.query.filter_by(cust_id=cust_id).order_by(CustInfo.base_dt.desc()).first()
    
    # 4. 해당 신청 건의 AI 예측 결과 (LoanResult) 로드
    prediction = LoanResult.query.filter_by(applicant_id=applicant_id).first()
    
    # 5. 템플릿 렌더링 (application_detail.html을 사용한다고 가정)
    # 이 템플릿은 사용자가 직접 생성해야 합니다.
    return render_template('loan/user/application_detail.html',
                           application=application,
                           profile=profile,
                           prediction=prediction)