# apps/loan/views/expert_views.py

from flask import render_template, request, redirect, url_for, flash
from flask_login import login_required
from sqlalchemy import func

from apps.decorators import expert_required
from .. import loan
from ..dbmodels import LoanApplicantInfo, LoanDefaultAccount, LoanResult
from ..forms import LoanReviewForm, DefaultAccountForm
from apps.extensions import db
from datetime import datetime
from .user_views import role_required

@loan.route('/expert/dashboard', methods=['GET'])
@login_required
@expert_required
#@role_required('EXPERT')
def expert_dashboard():
    """전문가 대시보드: 심사 대기 목록 및 요약 정보"""
    
    # 1. 페이지네이션 변수 설정
    page = request.args.get('page', 1, type=int)
    PER_PAGE = 10 # 한 페이지에 표시할 항목 수 (원하는 대로 설정)
    
    # 2. 심사 대기 중인 신청 목록을 paginate() 객체로 로드
    pending_applications = (
        LoanApplicantInfo.query
        .filter_by(loan_status='심사대기')
        .order_by(LoanApplicantInfo.applicant_date.asc())
        .paginate(page=page, per_page=PER_PAGE, error_out=False) # <--- **수정된 부분**
    )
    
    # 3. 통계 요약 (이전에 요청하신 format_number 없이 콤마를 추가하는 방식 유지)
    total_applications = LoanApplicantInfo.query.count()
    total_approved = LoanApplicantInfo.query.filter_by(loan_status='승인').count()
    total_default = LoanDefaultAccount.query.filter_by(loan_default='Yes').count()
    
    # 포맷팅된 문자열을 템플릿에 전달
    formatted_total_applications = f"{total_applications:,}"
    formatted_total_approved = f"{total_approved:,}"
    formatted_total_default = f"{total_default:,}"
    
    return render_template('loan/expert/dashboard.html', 
                            pending_applications=pending_applications, # 이제 Pagination 객체
                            total_applications=formatted_total_applications, 
                            total_approved=formatted_total_approved,
                            total_default=formatted_total_default)

@loan.route('/expert/review/<applicant_id>', methods=['GET', 'POST'])
@login_required
@expert_required
#@role_required('EXPERT')
def review_detail(applicant_id):
    """대출 신청 심사 상세 (R, U)"""
    application = LoanApplicantInfo.query.filter_by(applicant_id=applicant_id).first_or_404()
    
    # 관련 정보 로드
    customer = application.applicant_user.customer_info[0] if application.applicant_user.customer_info else None
    prediction = LoanResult.query.filter_by(applicant_id=applicant_id).first()
    
    form = LoanReviewForm(obj=application) # 기존 데이터로 폼 초기화
    
    if form.validate_on_submit():
        try:
            # LoanApplicantInfo 상태 업데이트 (U)
            application.loan_status = form.loan_status.data
            
            # NOTE: 심사 의견(expert_notes)을 저장할 필드가 LoanApplicantInfo 모델에 없으므로, 
            # 실제라면 여기에 히스토리/노트 테이블에 저장하는 로직 추가 필요.
            
            db.session.commit()
            flash(f"신청 ID {applicant_id}의 심사 상태가 '{application.loan_status}'로 업데이트되었습니다.", "success")
            return redirect(url_for('loan.expert_dashboard'))
        except Exception as e:
            db.session.rollback()
            flash(f"심사 상태 업데이트 중 오류 발생: {e}", "danger")

    return render_template('loan/expert/review_detail.html', 
                           form=form, 
                           application=application, 
                           customer=customer, 
                           prediction=prediction)

@loan.route('/expert/default/register', methods=['GET', 'POST'])
@login_required
@expert_required
#@role_required('EXPERT')
def default_register():
    """연체 계좌 (LoanDefaultAccount) 생성 및 수정 (C, U)"""
    form = DefaultAccountForm()
    
    if form.validate_on_submit():
        account_id = form.loan_account_id.data
        existing_account = LoanDefaultAccount.query.get(account_id)
        
        try:
            if existing_account:
                # Update (U)
                existing_account.loan_default = form.loan_default.data
                flash(f"계좌 ID {account_id}의 상태가 업데이트되었습니다.", "success")
            else:
                # Create (C)
                new_account = LoanDefaultAccount(
                    loan_account_id=account_id,
                    registration_date=datetime.now().date(),
                    registration_time=datetime.now().strftime('%H%M%S'),
                    loan_default=form.loan_default.data
                )
                db.session.add(new_account)
                flash(f"새로운 연체 계좌 ID {account_id}가 등록되었습니다.", "success")
            
            db.session.commit()
            return redirect(url_for('loan.expert_dashboard'))
        
        except Exception as e:
            db.session.rollback()
            flash(f"계좌 등록/업데이트 중 오류 발생: {e}", "danger")

    # 연체 계좌 목록 조회 (R)
    recent_defaults = LoanDefaultAccount.query.order_by(LoanDefaultAccount.registration_date.desc()).limit(10).all()

    return render_template('loan/expert/default_register.html', 
                           form=form,
                           recent_defaults=recent_defaults)
