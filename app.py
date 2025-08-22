from flask import Flask, render_template, request, jsonify, redirect, url_for
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
import os
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import yfinance as yf
import requests
from PIL import Image
import cv2
import pytesseract
import re
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
import plotly.graph_objs as go
import plotly.utils
from bs4 import BeautifulSoup
import schedule
import threading
import time
import google.generativeai as genai
from typing import List, Dict, Any
from flask_migrate import Migrate



app = Flask(__name__)
CORS(app)

# Basic config
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev_secret_change_me')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///finance.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Gemini AI Configuration
# GEMINI_API_KEY = 'AIzaSyA7lSvC-48ak-FX9KGfpwM1PCugxiPa08w'
# if GEMINI_API_KEY != 'AIzaSyA7lSvC-48ak-FX9KGfpwM1PCugxiPa08w':
#     genai.configure(api_key=GEMINI_API_KEY)

GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', 'AIzaSyA7lSvC-48ak-FX9KGfpwM1PCugxiPa08w')
try:
    if GEMINI_API_KEY and GEMINI_API_KEY != 'AIzaSyA7lSvC-48ak-FX9KGfpwM1PCugxiPa08w':
        genai.configure(api_key=GEMINI_API_KEY)
        print("Gemini AI configured successfully")
    else:
        print("Gemini API key not set or using placeholder")
except Exception as e:
    print(f"Failed to configure Gemini AI: {e}")



db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


migrate = Migrate(app, db)
# Configure upload folder
UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

############################
# Database Models
############################

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    nickname = db.Column(db.String(100), nullable=True)  # New nickname field
    salary = db.Column(db.Float, default=0.0)  # New salary field
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    starting_balance = db.Column(db.Float, default=0.0)
    budget_json = db.Column(db.Text, default='{}')

    def to_public_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'nickname': self.nickname,
            'salary': self.salary,
            'starting_balance': self.starting_balance
        }

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date = db.Column(db.String(10), nullable=False)  # YYYY-MM-DD
    amount = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(120), default='Other')
    description = db.Column(db.String(255), default='')
    type = db.Column(db.String(10), default='expense')  # expense|income

    def to_dict(self):
        return {
            'id': self.id,
            'date': self.date,
            'amount': float(self.amount),
            'category': self.category,
            'description': self.description,
            'type': self.type
        }

class Goal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    target_amount = db.Column(db.Float, nullable=False)
    current_amount = db.Column(db.Float, default=0.0)
    deadline = db.Column(db.String(10))
    category = db.Column(db.String(50), default='savings')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'target_amount': float(self.target_amount),
            'current_amount': float(self.current_amount),
            'deadline': self.deadline,
            'category': self.category
        }

class Debt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    interest_rate = db.Column(db.Float, default=0.0)
    minimum_payment = db.Column(db.Float, default=0.0)
    due_date = db.Column(db.String(10))

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'amount': float(self.amount),
            'interest_rate': float(self.interest_rate),
            'minimum_payment': float(self.minimum_payment),
            'due_date': self.due_date
        }

class Saving(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    interest_rate = db.Column(db.Float, default=0.0)
    type = db.Column(db.String(50), default='savings_account')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'amount': float(self.amount),
            'interest_rate': float(self.interest_rate),
            'type': self.type
        }

# New Models for Enhanced Features
class Portfolio(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    symbol = db.Column(db.String(20), nullable=False)
    shares = db.Column(db.Float, nullable=False)
    avg_price = db.Column(db.Float, nullable=False)
    purchase_date = db.Column(db.String(10))
    notes = db.Column(db.String(255))

    def to_dict(self):
        return {
            'id': self.id,
            'symbol': self.symbol,
            'shares': float(self.shares),
            'avg_price': float(self.avg_price),
            'purchase_date': self.purchase_date,
            'notes': self.notes
        }

class TaxSuggestion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    suggestion = db.Column(db.String(500), nullable=False)
    amount = db.Column(db.Float, default=0.0)
    priority = db.Column(db.String(20), default='medium')  # low, medium, high
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'category': self.category,
            'suggestion': self.suggestion,
            'amount': float(self.amount),
            'priority': self.priority,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class BudgetPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    allocated_amount = db.Column(db.Float, nullable=False)
    actual_amount = db.Column(db.Float, default=0.0)
    month_year = db.Column(db.String(7))  # YYYY-MM format
    notes = db.Column(db.String(255))

    def to_dict(self):
        return {
            'id': self.id,
            'category': self.category,
            'allocated_amount': float(self.allocated_amount),
            'actual_amount': float(self.actual_amount),
            'month_year': self.month_year,
            'notes': self.notes
        }

class InvestmentRecommendation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    investment_type = db.Column(db.String(100), nullable=False)
    recommendation = db.Column(db.String(500), nullable=False)
    amount = db.Column(db.Float, default=0.0)
    risk_level = db.Column(db.String(20), default='moderate')
    expected_return = db.Column(db.String(50), default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'investment_type': self.investment_type,
            'recommendation': self.recommendation,
            'amount': float(self.amount),
            'risk_level': self.risk_level,
            'expected_return': self.expected_return,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message = db.Column(db.Text, nullable=False)
    response = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'message': self.message,
            'response': self.response,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

from werkzeug.security import generate_password_hash, check_password_hash

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@login_manager.unauthorized_handler
def handle_unauthorized():
    # For API endpoints, return JSON instead of redirect
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Unauthorized'}), 401
    return redirect(url_for('login'))

class FinanceAI:
    def __init__(self):
        self.scaler = StandardScaler()
        self.model = RandomForestRegressor(n_estimators=100, random_state=42)
        
    def analyze_spending_patterns(self, transactions):
        """Analyze spending patterns and provide insights"""
        if not transactions:
            return {"message": "No transactions to analyze"}
        
        df = pd.DataFrame(transactions)
        df['date'] = pd.to_datetime(df['date'])
        df['amount'] = pd.to_numeric(df['amount'])
        
        # Category analysis
        category_spending = df.groupby('category')['amount'].sum().sort_values(ascending=False)
        
        # Monthly trends
        df['month'] = df['date'].dt.to_period('M')
        monthly_spending = df.groupby('month')['amount'].sum()
        
        # Spending insights
        avg_daily = df.groupby(df['date'].dt.date)['amount'].sum().mean()
        top_categories = category_spending.head(3).to_dict()
        
        return {
            "total_spent": df['amount'].sum(),
            "avg_daily_spending": avg_daily,
            "top_spending_categories": top_categories,
            "monthly_trend": monthly_spending.to_dict(),
            "recommendations": self.generate_recommendations(df)
        }
    
    def generate_recommendations(self, df):
        """Generate personalized financial recommendations"""
        recommendations = []
        
        # Analyze spending patterns
        category_spending = df.groupby('category')['amount'].sum()
        total_spending = df['amount'].sum()
        
        # Check for high-spending categories
        for category, amount in category_spending.items():
            if amount > total_spending * 0.3:  # More than 30% of total spending
                recommendations.append(f"Consider reducing spending in {category} category")
        
        # Check for frequent small transactions
        small_transactions = df[df['amount'] < 10]
        if len(small_transactions) > len(df) * 0.5:
            recommendations.append("You have many small transactions. Consider consolidating purchases to save money.")
        
        # Check for weekend vs weekday spending
        df['day_of_week'] = df['date'].dt.day_name()
        weekend_spending = df[df['day_of_week'].isin(['Saturday', 'Sunday'])]['amount'].sum()
        weekday_spending = df[~df['day_of_week'].isin(['Saturday', 'Sunday'])]['amount'].sum()
        
        if weekend_spending > weekday_spending * 1.5:
            recommendations.append("Your weekend spending is significantly higher. Consider setting weekend spending limits.")
        
        return recommendations
    
    def predict_future_expenses(self, transactions, months_ahead=3):
        """Predict future expenses based on historical data"""
        if len(transactions) < 10:
            return {"message": "Need more transaction data for accurate predictions"}
        
        df = pd.DataFrame(transactions)
        df['date'] = pd.to_datetime(df['date'])
        df['amount'] = pd.to_numeric(df['amount'])
        
        # Create features
        df['month'] = df['date'].dt.month
        df['day'] = df['date'].dt.day
        df['day_of_week'] = df['date'].dt.dayofweek
        
        # Monthly aggregation
        monthly_data = df.groupby(df['date'].dt.to_period('M')).agg({
            'amount': ['sum', 'mean', 'count']
        }).reset_index()
        
        monthly_data.columns = ['month', 'total_amount', 'avg_amount', 'transaction_count']
        
        if len(monthly_data) < 3:
            return {"message": "Need at least 3 months of data for predictions"}
        
        # Simple prediction using moving average
        predicted_amount = monthly_data['total_amount'].tail(3).mean()
        
        return {
            "predicted_monthly_expense": predicted_amount,
            "confidence_level": "Medium",
            "factors_considered": ["Historical spending", "Seasonal patterns", "Transaction frequency"]
        }
    
    def suggest_investments(self, risk_profile="moderate", investment_amount=1000):
        """Suggest investment opportunities based on risk profile"""
        suggestions = {
            "low": [
                {"type": "High-Yield Savings", "allocation": 0.4, "expected_return": "2-3%"},
                {"type": "Government Bonds", "allocation": 0.3, "expected_return": "3-4%"},
                {"type": "Blue-Chip Stocks", "allocation": 0.2, "expected_return": "6-8%"},
                {"type": "Index Funds", "allocation": 0.1, "expected_return": "7-9%"}
            ],
            "moderate": [
                {"type": "Index Funds", "allocation": 0.4, "expected_return": "7-9%"},
                {"type": "Blue-Chip Stocks", "allocation": 0.3, "expected_return": "6-8%"},
                {"type": "Government Bonds", "allocation": 0.2, "expected_return": "3-4%"},
                {"type": "High-Yield Savings", "allocation": 0.1, "expected_return": "2-3%"}
            ],
            "high": [
                {"type": "Growth Stocks", "allocation": 0.5, "expected_return": "10-15%"},
                {"type": "Index Funds", "allocation": 0.3, "expected_return": "7-9%"},
                {"type": "Blue-Chip Stocks", "allocation": 0.2, "expected_return": "6-8%"}
            ]
        }
        
        return {
            "risk_profile": risk_profile,
            "investment_amount": investment_amount,
            "suggestions": suggestions.get(risk_profile, suggestions["moderate"]),
            "total_expected_return": "6-10%"
        }

# Initialize AI
finance_ai = FinanceAI()

class EnhancedFinanceAI:
    def __init__(self):
        self.model = None
        # if GEMINI_API_KEY != 'your_gemini_api_key_here':
        #     try:
        #         self.model = genai.GenerativeModel('gemini-pro')
        #     except Exception as e:
        #         print(f"Failed to initialize Gemini AI: {e}")
        try:
            # Check if API key is configured and valid
            if GEMINI_API_KEY and GEMINI_API_KEY != 'AIzaSyA7lSvC-48ak-FX9KGfpwM1PCugxiPa08w':
                self.model = genai.GenerativeModel('gemini-pro')
                print("Gemini AI model initialized successfully")
            else:
                print("Gemini API key not configured properly")
        except Exception as e:
            print(f"Failed to initialize Gemini AI: {e}")
            self.model = None


    def get_tax_suggestions(self, salary: float, investments: List[Dict], age: int = 30) -> List[Dict]:
        """Get tax-saving suggestions based on salary and investments"""
        suggestions = []
        
        # PPF (Public Provident Fund)
        if salary > 500000:  # Above 5L threshold
            suggestions.append({
                "category": "PPF (Public Provident Fund)",
                "suggestion": "Invest up to ₹1.5 lakhs annually in PPF for tax deduction under Section 80C",
                "amount": 150000,
                "priority": "high",
                "benefit": "Tax deduction up to ₹1.5L under Section 80C"
            })
        
        # ELSS (Equity Linked Savings Scheme)
        if salary > 300000:
            suggestions.append({
                "category": "ELSS (Equity Linked Savings Scheme)",
                "suggestion": "Invest in ELSS mutual funds for tax deduction under Section 80C",
                "amount": 150000,
                "priority": "high",
                "benefit": "Tax deduction under Section 80C, potential for higher returns"
            })
        
        # NPS (National Pension System)
        if salary > 700000:
            suggestions.append({
                "category": "NPS (National Pension System)",
                "suggestion": "Contribute to NPS for additional tax deduction under Section 80CCD(1B)",
                "amount": 50000,
                "priority": "medium",
                "benefit": "Additional tax deduction of ₹50,000 under Section 80CCD(1B)"
            })
        
        # Health Insurance
        suggestions.append({
            "category": "Health Insurance",
            "suggestion": "Purchase health insurance for tax deduction under Section 80D",
            "amount": 25000,
            "priority": "high",
            "benefit": "Tax deduction up to ₹25,000 for health insurance premiums"
        })
        
        # Home Loan Interest
        if salary > 800000:
            suggestions.append({
                "category": "Home Loan Interest",
                "suggestion": "Consider home loan for tax deduction under Section 24(b)",
                "amount": 200000,
                "priority": "medium",
                "benefit": "Tax deduction up to ₹2 lakhs on home loan interest"
            })
        
        # HRA (House Rent Allowance)
        if salary > 400000:
            suggestions.append({
                "category": "HRA (House Rent Allowance)",
                "suggestion": "Optimize HRA exemption by providing proper rent receipts",
                "amount": 0,
                "priority": "medium",
                "benefit": "Tax exemption on HRA based on actual rent paid"
            })
        
        return suggestions
    
    def create_budget_plan(self, salary: float, debts: List[Dict], goals: List[Dict], 
                          monthly_expenses: float) -> Dict:
        """Create comprehensive budget plan for debt repayment and goal achievement"""
        
        # Calculate take-home salary (assuming 30% tax and deductions)
        take_home = salary * 0.7
        
        # Essential expenses (50% of take-home)
        essential_expenses = take_home * 0.5
        
        # Debt repayment allocation (20% of take-home)
        debt_allocation = take_home * 0.2
        
        # Savings and investments (20% of take-home)
        savings_allocation = take_home * 0.2
        
        # Discretionary spending (10% of take-home)
        discretionary = take_home * 0.1
        
        # Debt repayment strategy
        debt_strategy = self._calculate_debt_strategy(debts, debt_allocation)
        
        # Goal funding strategy
        goal_strategy = self._calculate_goal_strategy(goals, savings_allocation)
        
        return {
            "monthly_income": salary,
            "take_home_salary": take_home,
            "budget_allocation": {
                "essential_expenses": essential_expenses,
                "debt_repayment": debt_allocation,
                "savings_investments": savings_allocation,
                "discretionary_spending": discretionary
            },
            "debt_strategy": debt_strategy,
            "goal_strategy": goal_strategy,
            "monthly_savings_target": savings_allocation,
            "debt_free_timeline": self._calculate_debt_free_timeline(debts, debt_allocation)
        }
    
    def _calculate_debt_strategy(self, debts: List[Dict], monthly_allocation: float) -> Dict:
        """Calculate optimal debt repayment strategy"""
        if not debts:
            return {"message": "No debts to repay"}
        
        # Sort debts by interest rate (highest first - avalanche method)
        sorted_debts = sorted(debts, key=lambda x: x['interest_rate'], reverse=True)
        
        strategy = {
            "priority_order": [],
            "monthly_payments": {},
            "total_interest_saved": 0,
            "debt_free_date": None
        }
        
        remaining_allocation = monthly_allocation
        
        for debt in sorted_debts:
            min_payment = debt.get('minimum_payment', 0)
            if remaining_allocation >= min_payment:
                strategy["priority_order"].append(debt['name'])
                strategy["monthly_payments"][debt['name']] = min_payment
                remaining_allocation -= min_payment
            else:
                strategy["monthly_payments"][debt['name']] = remaining_allocation
                remaining_allocation = 0
                break
        
        return strategy
    
    def _calculate_goal_strategy(self, goals: List[Dict], monthly_allocation: float) -> Dict:
        """Calculate goal funding strategy"""
        if not goals:
            return {"message": "No financial goals set"}
        
        strategy = {
            "goal_allocations": {},
            "monthly_contribution": monthly_allocation,
            "timeline_analysis": {}
        }
        
        total_priority = sum(1 for goal in goals)
        
        for goal in goals:
            # Allocate based on goal priority and timeline
            months_remaining = self._months_until_deadline(goal.get('deadline'))
            if months_remaining > 0:
                monthly_needed = (goal['target_amount'] - goal['current_amount']) / months_remaining
                allocation = min(monthly_needed, monthly_allocation / total_priority)
                
                strategy["goal_allocations"][goal['name']] = {
                    "monthly_contribution": allocation,
                    "months_remaining": months_remaining,
                    "target_amount": goal['target_amount'],
                    "current_amount": goal['current_amount']
                }
        
        return strategy
    
    def _months_until_deadline(self, deadline: str) -> int:
        """Calculate months until deadline"""
        if not deadline:
            return 12  # Default to 1 year
        
        try:
            deadline_date = datetime.strptime(deadline, '%Y-%m-%d')
            current_date = datetime.now()
            months = (deadline_date.year - current_date.year) * 12 + (deadline_date.month - current_date.month)
            return max(1, months)
        except:
            return 12
    
    def _calculate_debt_free_timeline(self, debts: List[Dict], monthly_allocation: float) -> str:
        """Calculate when user will be debt-free"""
        if not debts:
            return "No debts to repay"
        
        total_debt = sum(debt['amount'] for debt in debts)
        avg_interest = sum(debt['interest_rate'] for debt in debts) / len(debts)
        
        # Simple calculation (ignoring compound interest for simplicity)
        months_needed = total_debt / monthly_allocation
        years_needed = months_needed / 12
        
        if years_needed <= 1:
            return f"{months_needed:.0f} months"
        else:
            return f"{years_needed:.1f} years"
    
    def get_investment_recommendations(self, salary: float, risk_profile: str, 
                                     investment_amount: float, age: int = 30) -> List[Dict]:
        """Get comprehensive investment recommendations"""
        
        recommendations = []
        
        # Emergency Fund
        emergency_fund = salary * 6  # 6 months salary
        recommendations.append({
            "investment_type": "Emergency Fund",
            "recommendation": f"Maintain emergency fund of ₹{emergency_fund:,.0f} in high-yield savings account",
            "amount": emergency_fund,
            "risk_level": "low",
            "expected_return": "3-4% annually",
            "priority": "high"
        })
        
        # PPF
        recommendations.append({
            "investment_type": "PPF (Public Provident Fund)",
            "recommendation": "Invest ₹1.5 lakhs annually for tax benefits and guaranteed returns",
            "amount": 150000,
            "risk_level": "low",
            "expected_return": "7.1% annually (current rate)",
            "priority": "high"
        })
        
        # Mutual Funds based on risk profile
        if risk_profile == "low":
            recommendations.append({
                "investment_type": "Large Cap Mutual Funds",
                "recommendation": "Invest in large-cap mutual funds for stable returns",
                "amount": investment_amount * 0.4,
                "risk_level": "low",
                "expected_return": "8-12% annually",
                "priority": "medium"
            })
        elif risk_profile == "moderate":
            recommendations.append({
                "investment_type": "Balanced Mutual Funds",
                "recommendation": "Invest in balanced funds for moderate risk-return profile",
                "amount": investment_amount * 0.5,
                "risk_level": "moderate",
                "expected_return": "10-15% annually",
                "priority": "medium"
            })
        else:  # high risk
            recommendations.append({
                "investment_type": "Equity Mutual Funds",
                "recommendation": "Invest in equity funds for higher growth potential",
                "amount": investment_amount * 0.6,
                "risk_level": "high",
                "expected_return": "12-18% annually",
                "priority": "medium"
            })
        
        # Gold Investment
        recommendations.append({
            "investment_type": "Gold (Sovereign Gold Bonds)",
            "recommendation": "Invest in Sovereign Gold Bonds for portfolio diversification",
            "amount": investment_amount * 0.1,
            "risk_level": "low",
            "expected_return": "2.5% + gold price appreciation",
            "priority": "low"
        })
        
        # NPS for retirement
        if age < 50:
            recommendations.append({
                "investment_type": "NPS (National Pension System)",
                "recommendation": "Start NPS contributions for retirement planning and tax benefits",
                "amount": 50000,
                "risk_level": "moderate",
                "expected_return": "8-12% annually",
                "priority": "medium"
            })
        
        return recommendations
    
    # def chat_with_ai(self, message: str, user_context: Dict) -> str:
    #     """Chat with Gemini AI for financial advice"""
    #     if not self.model:
    #         return "AI assistant is not available. Please check your API key configuration."
        
    #     try:
    #         # Create context-aware prompt
    #         context_prompt = f"""
    #         You are a financial advisor AI assistant. The user has the following financial profile:
    #         - Salary: ₹{user_context.get('salary', 0):,.0f}
    #         - Current balance: ₹{user_context.get('balance', 0):,.0f}
    #         - Age: {user_context.get('age', 30)}
            
    #         User's question: {message}
            
    #         Please provide helpful, practical financial advice in a friendly tone. Focus on Indian financial context, 
    #         tax benefits, and actionable steps. Keep your response concise but informative.
    #         """
            
    #         response = self.model.generate_content(context_prompt)
    #         return response.text
    #     except Exception as e:
    #         return f"I'm sorry, I encountered an error: {str(e)}. Please try again later."

    def chat_with_ai(self, message: str, user_context: Dict) -> str:
        """Chat with Gemini AI for financial advice"""
        if not self.model:
            return "AI assistant is currently unavailable. Please check your Gemini API key configuration in the settings."
        
        try:
            # Create context-aware prompt
            context_prompt = f"""
            You are a financial advisor AI assistant. The user has the following financial profile:
            - Salary: ₹{user_context.get('salary', 0):,.0f}
            - Current balance: ₹{user_context.get('balance', 0):,.0f}
            - Age: {user_context.get('age', 30)}
            
            User's question: {message}
            
            Please provide helpful, practical financial advice in a friendly tone. Focus on Indian financial context, 
            tax benefits, and actionable steps. Keep your response concise but informative.
            """
            
            response = self.model.generate_content(context_prompt)
            return response.text
        except Exception as e:
            error_msg = str(e).lower()
            if "api key" in error_msg or "key" in error_msg:
                return "API key error: Please check your Gemini AI API key configuration."
            elif "quota" in error_msg or "limit" in error_msg:
                return "API quota exceeded: Please try again later or check your API usage limits."
            else:
                return f"I'm sorry, I encountered an error: {str(e)}. Please try again later."

# Initialize Enhanced AI
enhanced_ai = EnhancedFinanceAI()

# def normalize_date_str(date_str):
#     try:
#         if isinstance(date_str, str) and len(date_str) == 10 and date_str[4] == '-' and date_str[7] == '-':
#             return date_str
#         # Try common MM/DD/YYYY
#         m = re.search(r'(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{2,4})', str(date_str))
#         if m:
#             mm, dd, yyyy = m.group(1), m.group(2), m.group(3)
#             if len(yyyy) == 2:
#                 yyyy = '20' + yyyy
#             return f"{int(yyyy):04d}-{int(mm):02d}-{int(dd):02d}"
#         # Fallback to today
#         return datetime.now().strftime('%Y-%m-%d')
#     except:
#         return datetime.now().strftime('%Y-%m-%d')
def normalize_date_str(date_str):
    try:
        # Already in ISO format
        if isinstance(date_str, str) and len(date_str) == 10 and date_str[4] == '-' and date_str[7] == '-':
            return date_str

        # Match DD/MM/YYYY or MM/DD/YYYY or variants
        m = re.match(r'^(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{2,4})$', str(date_str).strip())
        if m:
            part1, part2, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if year < 100:  # e.g. 19 -> 2019
                year += 2000
            # If either part1 or part2 > 12, it's the day
            if part1 > 12:
                # Then we assume DD/MM/YYYY
                day, month = part1, part2
            elif part2 > 12:
                # Then we assume MM/DD/YYYY
                month, day = part1, part2
            else:
                # Both <= 12: ambiguous, default to DD/MM/YYYY which is most common in your data
                day, month = part1, part2
            # Return normalized
            return f"{year:04d}-{month:02d}-{day:02d}"

        # If it can be parsed by pandas, do so (as last resort)
        try:
            return pd.to_datetime(date_str).strftime('%Y-%m-%d')
        except Exception:
            pass

        # Fallback to today
        return datetime.now().strftime('%Y-%m-%d')
    except Exception:
        return datetime.now().strftime('%Y-%m-%d')

def extract_transaction_from_image(image_path):
    """Extract transaction details from uploaded image using OCR"""
    try:
        # Read image
        image = cv2.imread(image_path)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply OCR
        text = pytesseract.image_to_string(gray)
        
        # Extract amount (look for currency patterns)
        amount_pattern = r'\$[\d,]+\.?\d*'
        amounts = re.findall(amount_pattern, text)
        
        # Extract date
        date_pattern = r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}'
        dates = re.findall(date_pattern, text)
        
        # Extract merchant name (look for common patterns)
        merchant_pattern = r'[A-Z][A-Z\s]+(?:LLC|INC|CORP|LTD)'
        merchants = re.findall(merchant_pattern, text)
        
        # Normalize amount: strip $ and commas, parse to float if possible
        raw_amount = amounts[0] if amounts else None
        parsed_amount = None
        if raw_amount:
            try:
                parsed_amount = float(raw_amount.replace('$', '').replace(',', ''))
            except Exception:
                parsed_amount = None

        extracted_data = {
            "amount": parsed_amount,
            "date": dates[0] if dates else datetime.now().strftime("%Y-%m-%d"),
            "merchant": merchants[0] if merchants else "Unknown",
            "category": "Other",
            "confidence": "Medium"
        }
        
        return extracted_data
    except Exception as e:
        return {"error": str(e)}

def get_financial_news():
    """Fetch financial news from free sources"""
    limit_param = request.args.get('limit')
    limit = int(limit_param) if (limit_param and limit_param.isdigit()) else None
    
    # Try multiple news sources for better coverage
    all_news = []
    
    try:
        # Source 1: Alpha Vantage News API (free tier)
        try:
            alpha_url = "https://www.alphavantage.co/query?function=NEWS_SENTIMENT&topics=technology&apikey=demo"
            alpha_response = requests.get(alpha_url, timeout=8)
            if alpha_response.status_code == 200:
                alpha_data = alpha_response.json()
                if 'feed' in alpha_data:
                    for item in alpha_data['feed'][:10]:
                        all_news.append({
                            'title': item.get('title', ''),
                            'summary': item.get('summary', ''),
                            'url': item.get('url', ''),
                            'source': item.get('source', 'Alpha Vantage'),
                            'published_at': item.get('time_published', ''),
                            'sentiment': item.get('overall_sentiment_label', 'neutral')
                        })
        except Exception as e:
            print(f"Alpha Vantage API error: {e}")
        
        # Source 2: NewsAPI (free tier - limited but good)
        try:
            newsapi_url = "https://newsapi.org/v2/top-headlines?country=us&category=business&apiKey=3f81a41fb3b743c59bd3f5592fa7f284"
            # Note: You'll need to sign up for a free API key at newsapi.org
            # For now, we'll use a demo approach
        except Exception as e:
            print(f"NewsAPI error: {e}")
        
        # Source 3: Enhanced static data with more variety
        static_news = [
            {
                "title": "Global Markets Rally as Tech Giants Report Strong Earnings",
                "summary": "Major technology companies exceeded quarterly expectations, driving market optimism and pushing indices to new highs.",
                "url": "https://www.reuters.com/markets/",
                "source": "Reuters",
                "published_at": datetime.now().isoformat(),
                "sentiment": "positive"
            },
            {
                "title": "Federal Reserve Signals Potential Rate Cut in Coming Months",
                "summary": "Central bank officials hint at monetary policy adjustments to support economic growth amid inflation concerns.",
                "url": "https://www.bloomberg.com/markets",
                "source": "Bloomberg",
                "published_at": datetime.now().isoformat(),
                "sentiment": "positive"
            },
            {
                "title": "Cryptocurrency Markets Experience Significant Volatility",
                "summary": "Bitcoin and other digital assets show dramatic price swings as regulatory developments continue to unfold.",
                "url": "https://www.cnbc.com/finance/",
                "source": "CNBC",
                "published_at": datetime.now().isoformat(),
                "sentiment": "neutral"
            },
            {
                "title": "European Markets Open Higher on Strong Economic Data",
                "summary": "Positive manufacturing and services PMI readings boost investor confidence across European exchanges.",
                "url": "https://www.ft.com/markets",
                "source": "Financial Times",
                "published_at": datetime.now().isoformat(),
                "sentiment": "positive"
            },
            {
                "title": "Asian Markets Mixed as Trade Tensions Persist",
                "summary": "Regional indices show varied performance amid ongoing geopolitical and trade uncertainties.",
                "url": "https://www.scmp.com/business",
                "source": "South China Morning Post",
                "published_at": datetime.now().isoformat(),
                "sentiment": "neutral"
            },
            {
                "title": "Oil Prices Surge on Supply Concerns and Geopolitical Tensions",
                "summary": "Crude oil futures climb as production cuts and regional conflicts impact global supply chains.",
                "url": "https://www.rigzone.com/news/",
                "source": "Rigzone",
                "published_at": datetime.now().isoformat(),
                "sentiment": "negative"
            },
            {
                "title": "Renewable Energy Stocks Outperform Traditional Energy Sector",
                "summary": "Clean energy companies show strong growth as global transition to sustainable energy accelerates.",
                "url": "https://www.greentechmedia.com/",
                "source": "Greentech Media",
                "published_at": datetime.now().isoformat(),
                "sentiment": "positive"
            },
            {
                "title": "Banking Sector Faces Regulatory Changes and Digital Transformation",
                "summary": "Traditional banks adapt to new regulations while investing heavily in digital infrastructure.",
                "url": "https://www.americanbanker.com/",
                "source": "American Banker",
                "published_at": datetime.now().isoformat(),
                "sentiment": "neutral"
            },
            {
                "title": "Real Estate Markets Show Signs of Stabilization",
                "summary": "Housing markets begin to balance as inventory levels improve and interest rates moderate.",
                "url": "https://www.housingwire.com/",
                "source": "HousingWire",
                "published_at": datetime.now().isoformat(),
                "sentiment": "positive"
            },
            {
                "title": "Emerging Markets Attract Investor Interest Amid Global Uncertainty",
                "summary": "Developing economies offer growth opportunities as investors seek diversification strategies.",
                "url": "https://www.emergingmarkets.org/",
                "source": "Emerging Markets",
                "published_at": datetime.now().isoformat(),
                "sentiment": "positive"
            }
        ]
        
        # Combine all sources and remove duplicates
        all_news.extend(static_news)
        
        # Remove duplicates based on title
        seen_titles = set()
        unique_news = []
        for news in all_news:
            if news['title'] not in seen_titles:
                seen_titles.add(news['title'])
                unique_news.append(news)
        
        # Sort by published date (newest first)
        unique_news.sort(key=lambda x: x.get('published_at', ''), reverse=True)
        
        if limit:
            unique_news = unique_news[:limit]
        
        return unique_news
        
    except Exception as e:
        print(f"News fetching error: {e}")
        # Return enhanced fallback
        return static_news[:limit] if limit else static_news

def get_stock_data(symbol):
    """Get stock data using yfinance"""
    try:
        stock = yf.Ticker(symbol)
        info = stock.info
        hist = stock.history(period="1mo")
        
        return {
            "symbol": symbol,
            "current_price": info.get('currentPrice', 0),
            "change": info.get('regularMarketChange', 0),
            "change_percent": info.get('regularMarketChangePercent', 0),
            "volume": info.get('volume', 0),
            "market_cap": info.get('marketCap', 0),
            "pe_ratio": info.get('trailingPE', 0),
            "dividend_yield": info.get('dividendYield', 0)
        }
    except:
        return {"error": f"Could not fetch data for {symbol}"}

def get_stockanalysis_data(symbol):
    """Get enhanced stock data from StockAnalysis.com structure"""
    try:
        # First try yfinance as primary source
        stock = yf.Ticker(symbol)
        info = stock.info
        
        # Enhanced data structure based on StockAnalysis.com format
        enhanced_data = {
            "symbol": symbol,
            "company_name": info.get('longName', 'Unknown'),
            "industry": info.get('industry', 'Unknown'),
            "current_price": info.get('currentPrice', 0),
            "change": info.get('regularMarketChange', 0),
            "change_percent": info.get('regularMarketChangePercent', 0),
            "volume": info.get('volume', 0),
            "market_cap": info.get('marketCap', 0),
            "pe_ratio": info.get('trailingPE', 0),
            "dividend_yield": info.get('dividendYield', 0),
            "sector": info.get('sector', 'Unknown'),
            "market_cap_formatted": format_market_cap(info.get('marketCap', 0)),
            "data_source": "Yahoo Finance (StockAnalysis.com compatible)"
        }
        
        return enhanced_data
    except Exception as e:
        return {"error": f"Could not fetch enhanced data for {symbol}: {str(e)}"}

def format_market_cap(market_cap):
    """Format market cap in readable format like StockAnalysis.com"""
    if not market_cap:
        return "N/A"
    
    if market_cap >= 1e12:
        return f"{market_cap/1e12:.2f}T"
    elif market_cap >= 1e9:
        return f"{market_cap/1e9:.2f}B"
    elif market_cap >= 1e6:
        return f"{market_cap/1e6:.2f}M"
    else:
        return f"{market_cap:,.0f}"

def get_enhanced_investment_suggestions(risk_profile="moderate", investment_amount=1000):
    """Get enhanced investment suggestions with real market data - Focus on Indian stocks"""
    # Enhanced stock suggestions based on Indian market data
    indian_stock_suggestions = {
        "low": [
            {"symbol": "RELIANCE.NS", "name": "Reliance Industries Limited", "type": "Large Cap", "allocation": 0.3, "expected_return": "8-12%", "risk": "Low"},
            {"symbol": "TCS.NS", "name": "Tata Consultancy Services Limited", "type": "IT Services", "allocation": 0.25, "expected_return": "7-10%", "risk": "Low"},
            {"symbol": "HDFCBANK.NS", "name": "HDFC Bank Limited", "type": "Banking", "allocation": 0.25, "expected_return": "6-9%", "risk": "Low"},
            {"symbol": "INFY.NS", "name": "Infosys Limited", "type": "IT Services", "allocation": 0.2, "expected_return": "7-10%", "risk": "Low"}
        ],
        "moderate": [
            {"symbol": "RELIANCE.NS", "name": "Reliance Industries Limited", "type": "Large Cap", "allocation": 0.25, "expected_return": "8-12%", "risk": "Moderate"},
            {"symbol": "TCS.NS", "name": "Tata Consultancy Services Limited", "type": "IT Services", "allocation": 0.2, "expected_return": "7-10%", "risk": "Moderate"},
            {"symbol": "HDFCBANK.NS", "name": "HDFC Bank Limited", "type": "Banking", "allocation": 0.2, "expected_return": "6-9%", "risk": "Moderate"},
            {"symbol": "ICICIBANK.NS", "name": "ICICI Bank Limited", "type": "Banking", "allocation": 0.15, "expected_return": "8-12%", "risk": "Moderate"},
            {"symbol": "HINDUNILVR.NS", "name": "Hindustan Unilever Limited", "type": "FMCG", "allocation": 0.1, "expected_return": "6-8%", "risk": "Moderate"},
            {"symbol": "ITC.NS", "name": "ITC Limited", "type": "FMCG", "allocation": 0.1, "expected_return": "7-10%", "risk": "Moderate"}
        ],
        "high": [
            {"symbol": "TATAMOTORS.NS", "name": "Tata Motors Limited", "type": "Automobile", "allocation": 0.25, "expected_return": "12-18%", "risk": "High"},
            {"symbol": "BAJFINANCE.NS", "name": "Bajaj Finance Limited", "type": "NBFC", "allocation": 0.2, "expected_return": "15-20%", "risk": "High"},
            {"symbol": "ADANIENT.NS", "name": "Adani Enterprises Limited", "type": "Diversified", "allocation": 0.2, "expected_return": "15-25%", "risk": "High"},
            {"symbol": "BHARTIARTL.NS", "name": "Bharti Airtel Limited", "type": "Telecom", "allocation": 0.15, "expected_return": "10-15%", "risk": "High"},
            {"symbol": "AXISBANK.NS", "name": "Axis Bank Limited", "type": "Banking", "allocation": 0.1, "expected_return": "12-18%", "risk": "High"},
            {"symbol": "SUNPHARMA.NS", "name": "Sun Pharmaceutical Industries Limited", "type": "Pharmaceuticals", "allocation": 0.1, "expected_return": "10-15%", "risk": "High"}
        ]
    }
    
    suggestions = indian_stock_suggestions.get(risk_profile, indian_stock_suggestions["moderate"])
    
    # Add real market data to suggestions
    enhanced_suggestions = []
    for suggestion in suggestions:
        try:
            # Get real market data for each suggested stock
            market_data = get_stockanalysis_data(suggestion["symbol"])
            if "error" not in market_data:
                suggestion.update({
                    "current_price": market_data.get("current_price", 0),
                    "market_cap": market_data.get("market_cap_formatted", "N/A"),
                    "pe_ratio": market_data.get("pe_ratio", 0),
                    "sector": market_data.get("sector", "Unknown"),
                    "company_name": market_data.get("company_name", suggestion["name"])
                })
        except:
            pass
        enhanced_suggestions.append(suggestion)
    
    return {
        "risk_profile": risk_profile,
        "investment_amount": investment_amount,
        "suggestions": enhanced_suggestions,
        "total_expected_return": "10-18%" if risk_profile == "high" else "7-12%",
        "data_source": "Indian Stock Market Data (NSE)",
        "market": "Indian Stock Market (NSE)"
    }

def get_indian_stock_data(symbol):
    """Get Indian stock data with NSE-specific information"""
    try:
        # Ensure symbol has .NS suffix for NSE
        if not symbol.endswith('.NS'):
            symbol = symbol + '.NS'
        
        stock = yf.Ticker(symbol)
        info = stock.info
        hist = stock.history(period="1mo")
        
        # Enhanced data structure for Indian stocks
        enhanced_data = {
            "symbol": symbol.replace('.NS', ''),  # Remove .NS for display
            "nse_symbol": symbol,
            "company_name": info.get('longName', 'Unknown'),
            "industry": info.get('industry', 'Unknown'),
            "current_price": info.get('currentPrice', 0),
            "change": info.get('regularMarketChange', 0),
            "change_percent": info.get('regularMarketChangePercent', 0),
            "volume": info.get('volume', 0),
            "market_cap": info.get('marketCap', 0),
            "pe_ratio": info.get('trailingPE', 0),
            "dividend_yield": info.get('dividendYield', 0),
            "sector": info.get('sector', 'Unknown'),
            "market_cap_formatted": format_market_cap(info.get('marketCap', 0)),
            "data_source": "NSE (National Stock Exchange of India)",
            "currency": "INR",
            "exchange": "NSE"
        }
        
        return enhanced_data
    except Exception as e:
        return {"error": f"Could not fetch Indian stock data for {symbol}: {str(e)}"}

def get_popular_indian_stocks():
    """Get list of popular Indian stocks for suggestions"""
    return [
        {"symbol": "RELIANCE", "name": "Reliance Industries", "sector": "Oil & Gas"},
        {"symbol": "TCS", "name": "Tata Consultancy Services", "sector": "IT"},
        {"symbol": "HDFCBANK", "name": "HDFC Bank", "sector": "Banking"},
        {"symbol": "INFY", "name": "Infosys", "sector": "IT"},
        {"symbol": "ICICIBANK", "name": "ICICI Bank", "sector": "Banking"},
        {"symbol": "HINDUNILVR", "name": "Hindustan Unilever", "sector": "FMCG"},
        {"symbol": "ITC", "name": "ITC Limited", "sector": "FMCG"},
        {"symbol": "SBIN", "name": "State Bank of India", "sector": "Banking"},
        {"symbol": "BHARTIARTL", "name": "Bharti Airtel", "sector": "Telecom"},
        {"symbol": "KOTAKBANK", "name": "Kotak Mahindra Bank", "sector": "Banking"},
        {"symbol": "AXISBANK", "name": "Axis Bank", "sector": "Banking"},
        {"symbol": "ASIANPAINT", "name": "Asian Paints", "sector": "Chemicals"},
        {"symbol": "MARUTI", "name": "Maruti Suzuki", "sector": "Automobile"},
        {"symbol": "TATAMOTORS", "name": "Tata Motors", "sector": "Automobile"},
        {"symbol": "BAJFINANCE", "name": "Bajaj Finance", "sector": "NBFC"},
        {"symbol": "WIPRO", "name": "Wipro", "sector": "IT"},
        {"symbol": "ULTRACEMCO", "name": "UltraTech Cement", "sector": "Cement"},
        {"symbol": "SUNPHARMA", "name": "Sun Pharmaceutical", "sector": "Pharmaceuticals"},
        {"symbol": "TITAN", "name": "Titan Company", "sector": "Consumer Goods"},
        {"symbol": "NESTLEIND", "name": "Nestle India", "sector": "FMCG"}
    ]

@app.route('/')
@login_required
def index():
    return render_template('index.html')

############################
# Auth Routes
############################

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.form or request.json or {}
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('index'))
        return render_template('login.html', error='Invalid email or password', email=email)
    return render_template('login.html')



@app.route('/api/gemini-api-key', methods=['POST', 'GET'])
@login_required
def gemini_api_key():
    if request.method == 'POST':
        data = request.json or {}
        api_key = data.get('api_key', '').strip()
        
        # In a real application, you'd store this securely per user
        # For now, we'll just update the global variable (not recommended for production)
        global GEMINI_API_KEY
        if api_key:
            GEMINI_API_KEY = api_key
            try:
                genai.configure(api_key=GEMINI_API_KEY)
                # Reinitialize the AI model
                enhanced_ai.model = genai.GenerativeModel('gemini-pro')
                return jsonify({"success": True, "message": "API key updated successfully"})
            except Exception as e:
                return jsonify({"success": False, "error": str(e)}), 400
        
        return jsonify({"success": False, "error": "API key is required"}), 400
    
    # GET request - return current status
    return jsonify({
        "configured": GEMINI_API_KEY != 'AIzaSyA7lSvC-48ak-FX9KGfpwM1PCugxiPa08w',
        "has_key": bool(GEMINI_API_KEY) and GEMINI_API_KEY != 'AIzaSyA7lSvC-48ak-FX9KGfpwM1PCugxiPa08w'
    })

@app.route('/settings/api')
@login_required
def api_settings():
    return render_template('api_settings.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.form or request.json or {}
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')
        nickname = data.get('nickname', '').strip()
        if not email or not password or not nickname:
            return render_template('register.html', error='Email, password and nickname are required', email=email, nickname=nickname)
        if User.query.filter_by(email=email).first():
            return render_template('register.html', error='Email already registered', email=email, nickname=nickname)
        user = User(email=email, password_hash=generate_password_hash(password), nickname=nickname)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        return redirect(url_for('index'))
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/api/transactions', methods=['GET', 'POST'])
@login_required
def transactions():
    if request.method == 'POST':
        data = request.json or {}
        tx = Transaction(
            user_id=current_user.id,
            date=normalize_date_str(data.get('date', datetime.now().strftime('%Y-%m-%d'))),
            amount=float(data.get('amount', 0)),
            category=data.get('category', 'Other'),
            description=data.get('description', ''),
            type=data.get('type', 'expense')
        )
        db.session.add(tx)
        db.session.commit()
        return jsonify({"success": True, "transaction": tx.to_dict()})
    txs = Transaction.query.filter_by(user_id=current_user.id).all()
    return jsonify([t.to_dict() for t in txs])

@app.route('/api/transactions/<int:transaction_id>', methods=['PUT', 'PATCH', 'DELETE'])
@login_required
def transaction_detail(transaction_id):
    tx = Transaction.query.filter_by(id=transaction_id, user_id=current_user.id).first()
    if not tx:
        return jsonify({"error": "Transaction not found"}), 404

    if request.method in ['PUT', 'PATCH']:
        data = request.json or {}
        if 'date' in data and data['date'] is not None:
            tx.date = normalize_date_str(data['date'])
        if 'amount' in data and data['amount'] is not None:
            tx.amount = float(data['amount'])
        if 'category' in data and data['category'] is not None:
            tx.category = data['category']
        if 'description' in data and data['description'] is not None:
            tx.description = data['description']
        if 'type' in data and data['type'] is not None:
            tx.type = data['type']
        db.session.commit()
        return jsonify({"success": True, "transaction": tx.to_dict()})

    if request.method == 'DELETE':
        db.session.delete(tx)
        db.session.commit()
        return jsonify({"success": True})

@app.route('/api/upload-receipt', methods=['POST'])
@login_required
def upload_receipt():
    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    if file:
        filename = f"receipt_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Extract transaction data from image
        extracted_data = extract_transaction_from_image(filepath)

        # Auto-create a transaction if amount was detected; otherwise return extracted data only
        created_transaction = None
        if isinstance(extracted_data, dict) and extracted_data.get('amount') is not None:
            tx = Transaction(
                user_id=current_user.id,
                date=normalize_date_str(extracted_data.get('date', datetime.now().strftime('%Y-%m-%d'))),
                amount=float(extracted_data.get('amount', 0)),
                category=extracted_data.get('category', 'Other'),
                description=extracted_data.get('merchant', 'Receipt Transaction'),
                type='expense'
            )
            db.session.add(tx)
            db.session.commit()
            created_transaction = tx.to_dict()
        
        return jsonify({
            "success": True,
            "extracted_data": extracted_data,
            "filename": filename,
            "transaction": created_transaction
        })

@app.route('/api/analysis')
@login_required
def get_analysis():
    txs = Transaction.query.filter_by(user_id=current_user.id).all()
    tx_dicts = [t.to_dict() for t in txs]
    analysis = finance_ai.analyze_spending_patterns(tx_dicts)
    prediction = finance_ai.predict_future_expenses(tx_dicts)
    
    return jsonify({
        "spending_analysis": analysis,
        "future_prediction": prediction
    })

@app.route('/api/investments/suggest')
@login_required
def suggest_investments():
    risk_profile = request.args.get('risk', 'moderate')
    amount = float(request.args.get('amount', 1000))
    
    # Use enhanced investment suggestions with Indian market data
    suggestions = get_enhanced_investment_suggestions(risk_profile, amount)
    
    # Add Indian stock ticker suggestions by risk profile
    indian_stock_buckets = {
        'low': ['RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS', 'INFY.NS'],
        'moderate': ['RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS', 'ICICIBANK.NS', 'HINDUNILVR.NS', 'ITC.NS'],
        'high': ['TATAMOTORS.NS', 'BAJFINANCE.NS', 'ADANIENT.NS', 'BHARTIARTL.NS', 'AXISBANK.NS', 'SUNPHARMA.NS']
    }
    suggestions['stock_suggestions'] = indian_stock_buckets.get(risk_profile, indian_stock_buckets['moderate'])
    return jsonify(suggestions)

@app.route('/api/stocks/<symbol>')
@login_required
def get_stock_info(symbol):
    # Use Indian stock data
    stock_data = get_indian_stock_data(symbol.upper())
    return jsonify(stock_data)

@app.route('/api/stocks/<symbol>/enhanced')
@login_required
def get_enhanced_stock_info(symbol):
    """Get enhanced stock information with additional metrics - Indian stocks"""
    try:
        # Ensure symbol has .NS suffix for NSE
        if not symbol.endswith('.NS'):
            symbol = symbol + '.NS'
        
        stock = yf.Ticker(symbol)
        info = stock.info
        hist = stock.history(period="1mo")
        
        # Calculate additional metrics
        if len(hist) > 0:
            current_price = hist['Close'].iloc[-1]
            price_1m_ago = hist['Close'].iloc[0]
            monthly_change = ((current_price - price_1m_ago) / price_1m_ago) * 100
        else:
            current_price = info.get('currentPrice', 0)
            monthly_change = 0
        
        enhanced_data = {
            "symbol": symbol.replace('.NS', ''),  # Remove .NS for display
            "nse_symbol": symbol,
            "company_name": info.get('longName', 'Unknown'),
            "industry": info.get('industry', 'Unknown'),
            "sector": info.get('sector', 'Unknown'),
            "current_price": current_price,
            "change": info.get('regularMarketChange', 0),
            "change_percent": info.get('regularMarketChangePercent', 0),
            "monthly_change": monthly_change,
            "volume": info.get('volume', 0),
            "market_cap": info.get('marketCap', 0),
            "market_cap_formatted": format_market_cap(info.get('marketCap', 0)),
            "pe_ratio": info.get('trailingPE', 0),
            "dividend_yield": info.get('dividendYield', 0),
            "beta": info.get('beta', 0),
            "fifty_two_week_high": info.get('fiftyTwoWeekHigh', 0),
            "fifty_two_week_low": info.get('fiftyTwoWeekLow', 0),
            "avg_volume": info.get('averageVolume', 0),
            "data_source": "NSE (National Stock Exchange of India)",
            "currency": "INR",
            "exchange": "NSE"
        }
        
        return jsonify(enhanced_data)
    except Exception as e:
        return jsonify({"error": f"Could not fetch Indian stock data for {symbol}: {str(e)}"})

@app.route('/api/stocks/popular/indian')
@login_required
def get_popular_indian_stocks_api():
    """Get popular Indian stocks for suggestions"""
    popular_stocks = get_popular_indian_stocks()
    return jsonify(popular_stocks)

@app.route('/api/news')
@login_required
def get_news():
    # If 'all' is set, return more items
    limit = 20 if request.args.get('all') else 5
    # Pass limit to underlying fetch via request args
    # Temporarily inject into request context by calling helper with query param
    # Simpler: call and slice here
    items = get_financial_news()
    if isinstance(items, list):
        return jsonify(items[:limit])
    return jsonify([])

@app.route('/news')
@login_required
def news_page():
    return render_template('news.html')

############################
# Watchlist Model and APIs
############################

class WatchedStock(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    symbol = db.Column(db.String(20), nullable=False)
    __table_args__ = (db.UniqueConstraint('user_id', 'symbol', name='uq_user_symbol'),)

    def to_dict(self):
        return { 'symbol': self.symbol }

@app.route('/api/watchlist', methods=['GET', 'POST'])
@login_required
def watchlist():
    if request.method == 'POST':
        data = request.json or {}
        symbol = (data.get('symbol') or '').upper().strip()
        if not symbol:
            return jsonify({'error': 'Symbol required'}), 400
        existing = WatchedStock.query.filter_by(user_id=current_user.id, symbol=symbol).first()
        if existing:
            return jsonify({'success': True, 'watch': existing.to_dict()})
        ws = WatchedStock(user_id=current_user.id, symbol=symbol)
        db.session.add(ws)
        db.session.commit()
        return jsonify({'success': True, 'watch': ws.to_dict()})
    items = WatchedStock.query.filter_by(user_id=current_user.id).all()
    return jsonify([w.to_dict() for w in items])

@app.route('/api/watchlist/<symbol>', methods=['DELETE'])
@login_required
def remove_from_watchlist(symbol):
    symbol = symbol.upper().strip()
    ws = WatchedStock.query.filter_by(user_id=current_user.id, symbol=symbol).first()
    if not ws:
        return jsonify({'error': 'Not found'}), 404
    db.session.delete(ws)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/api/budget', methods=['GET', 'POST'])
@login_required
def budget():
    if request.method == 'POST':
        data = request.json or {}
        try:
            current_user.budget_json = json.dumps(data)
            db.session.commit()
            return jsonify({"success": True})
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 400
    try:
        return jsonify(json.loads(current_user.budget_json or '{}'))
    except Exception:
        return jsonify({})

@app.route('/api/goals', methods=['GET', 'POST'])
@login_required
def goals():
    if request.method == 'POST':
        data = request.json or {}
        goal = Goal(
            user_id=current_user.id,
            name=data.get('name'),
            target_amount=float(data.get('target_amount')),
            current_amount=float(data.get('current_amount', 0)),
            deadline=normalize_date_str(data.get('deadline')) if data.get('deadline') else None,
            category=data.get('category', 'savings')
        )
        db.session.add(goal)
        db.session.commit()
        return jsonify({"success": True, "goal": goal.to_dict()})
    items = Goal.query.filter_by(user_id=current_user.id).all()
    return jsonify([g.to_dict() for g in items])

@app.route('/api/goals/<int:goal_id>', methods=['PUT', 'PATCH', 'DELETE'])
@login_required
def goal_detail(goal_id):
    goal = Goal.query.filter_by(id=goal_id, user_id=current_user.id).first()
    if not goal:
        return jsonify({"error": "Goal not found"}), 404

    if request.method in ['PUT', 'PATCH']:
        data = request.json or {}
        if 'name' in data and data['name'] is not None:
            goal.name = data['name']
        if 'target_amount' in data and data['target_amount'] is not None:
            goal.target_amount = float(data['target_amount'])
        if 'current_amount' in data and data['current_amount'] is not None:
            goal.current_amount = float(data['current_amount'])
        if 'deadline' in data:
            goal.deadline = normalize_date_str(data['deadline']) if data['deadline'] else None
        if 'category' in data and data['category'] is not None:
            goal.category = data['category']
        db.session.commit()
        return jsonify({"success": True, "goal": goal.to_dict()})

    if request.method == 'DELETE':
        db.session.delete(goal)
        db.session.commit()
        return jsonify({"success": True})

@app.route('/api/debts', methods=['GET', 'POST'])
@login_required
def debts():
    if request.method == 'POST':
        data = request.json or {}
        d = Debt(
            user_id=current_user.id,
            name=data.get('name'),
            amount=float(data.get('amount')),
            interest_rate=float(data.get('interest_rate', 0)),
            minimum_payment=float(data.get('minimum_payment', 0)),
            due_date=normalize_date_str(data.get('due_date')) if data.get('due_date') else None
        )
        db.session.add(d)
        db.session.commit()
        return jsonify({"success": True, "debt": d.to_dict()})
    items = Debt.query.filter_by(user_id=current_user.id).all()
    return jsonify([d.to_dict() for d in items])

@app.route('/api/debts/<int:debt_id>', methods=['PUT', 'PATCH', 'DELETE'])
@login_required
def debt_detail(debt_id):
    d = Debt.query.filter_by(id=debt_id, user_id=current_user.id).first()
    if not d:
        return jsonify({"error": "Debt not found"}), 404

    if request.method in ['PUT', 'PATCH']:
        data = request.json or {}
        if 'name' in data and data['name'] is not None:
            d.name = data['name']
        if 'amount' in data and data['amount'] is not None:
            d.amount = float(data['amount'])
        if 'interest_rate' in data and data['interest_rate'] is not None:
            d.interest_rate = float(data['interest_rate'])
        if 'minimum_payment' in data and data['minimum_payment'] is not None:
            d.minimum_payment = float(data['minimum_payment'])
        if 'due_date' in data:
            d.due_date = normalize_date_str(data['due_date']) if data['due_date'] else None
        db.session.commit()
        return jsonify({"success": True, "debt": d.to_dict()})

    if request.method == 'DELETE':
        db.session.delete(d)
        db.session.commit()
        return jsonify({"success": True})

@app.route('/api/savings', methods=['GET', 'POST'])
@login_required
def savings():
    if request.method == 'POST':
        data = request.json or {}
        s = Saving(
            user_id=current_user.id,
            name=data.get('name'),
            amount=float(data.get('amount')),
            interest_rate=float(data.get('interest_rate', 0)),
            type=data.get('type', 'savings_account')
        )
        db.session.add(s)
        db.session.commit()
        return jsonify({"success": True, "saving": s.to_dict()})
    items = Saving.query.filter_by(user_id=current_user.id).all()
    return jsonify([s.to_dict() for s in items])

@app.route('/api/savings/<int:saving_id>', methods=['PUT', 'PATCH', 'DELETE'])
@login_required
def savings_detail(saving_id):
    s = Saving.query.filter_by(id=saving_id, user_id=current_user.id).first()
    if not s:
        return jsonify({"error": "Saving not found"}), 404

    if request.method in ['PUT', 'PATCH']:
        data = request.json or {}
        if 'name' in data and data['name'] is not None:
            s.name = data['name']
        if 'amount' in data and data['amount'] is not None:
            s.amount = float(data['amount'])
        if 'interest_rate' in data and data['interest_rate'] is not None:
            s.interest_rate = float(data['interest_rate'])
        if 'type' in data and data['type'] is not None:
            s.type = data['type']
        db.session.commit()
        return jsonify({"success": True, "saving": s.to_dict()})

    if request.method == 'DELETE':
        db.session.delete(s)
        db.session.commit()
        return jsonify({"success": True})

@app.route('/api/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == 'POST':
        data = request.json or {}
        current_user.starting_balance = float(data.get('starting_balance', current_user.starting_balance or 0.0))
        current_user.nickname = data.get('nickname', current_user.nickname)
        current_user.salary = float(data.get('salary', current_user.salary or 0.0))
        db.session.commit()
        return jsonify({"success": True, "settings": {
            "starting_balance": current_user.starting_balance,
            "nickname": current_user.nickname,
            "salary": current_user.salary
        }})
    return jsonify({
        "starting_balance": current_user.starting_balance or 0.0,
        "nickname": current_user.nickname or "",
        "salary": current_user.salary or 0.0
    })

# New API Endpoints for Enhanced Features

@app.route('/api/portfolio', methods=['GET', 'POST'])
@login_required
def portfolio():
    if request.method == 'POST':
        data = request.json or {}
        portfolio_item = Portfolio(
            user_id=current_user.id,
            symbol=data.get('symbol', '').upper(),
            shares=float(data.get('shares', 0)),
            avg_price=float(data.get('avg_price', 0)),
            purchase_date=normalize_date_str(data.get('purchase_date')) if data.get('purchase_date') else None,
            notes=data.get('notes', '')
        )
        db.session.add(portfolio_item)
        db.session.commit()
        return jsonify({"success": True, "portfolio": portfolio_item.to_dict()})
    
    items = Portfolio.query.filter_by(user_id=current_user.id).all()
    portfolio_data = []
    
    for item in items:
        # Get live stock data
        stock_data = get_indian_stock_data(item.symbol)
        if "error" not in stock_data:
            portfolio_item = item.to_dict()
            portfolio_item.update({
                "current_price": stock_data.get("current_price", 0),
                "market_value": stock_data.get("current_price", 0) * item.shares,
                "unrealized_pnl": (stock_data.get("current_price", 0) - item.avg_price) * item.shares,
                "pnl_percentage": ((stock_data.get("current_price", 0) - item.avg_price) / item.avg_price * 100) if item.avg_price > 0 else 0
            })
            portfolio_data.append(portfolio_item)
        else:
            portfolio_data.append(item.to_dict())
    
    return jsonify(portfolio_data)

@app.route('/api/portfolio/<int:portfolio_id>', methods=['PUT', 'PATCH', 'DELETE'])
@login_required
def portfolio_detail(portfolio_id):
    portfolio_item = Portfolio.query.filter_by(id=portfolio_id, user_id=current_user.id).first()
    if not portfolio_item:
        return jsonify({"error": "Portfolio item not found"}), 404

    if request.method in ['PUT', 'PATCH']:
        data = request.json or {}
        if 'symbol' in data and data['symbol'] is not None:
            portfolio_item.symbol = data['symbol'].upper()
        if 'shares' in data and data['shares'] is not None:
            portfolio_item.shares = float(data['shares'])
        if 'avg_price' in data and data['avg_price'] is not None:
            portfolio_item.avg_price = float(data['avg_price'])
        if 'purchase_date' in data:
            portfolio_item.purchase_date = normalize_date_str(data['purchase_date']) if data['purchase_date'] else None
        if 'notes' in data and data['notes'] is not None:
            portfolio_item.notes = data['notes']
        db.session.commit()
        return jsonify({"success": True, "portfolio": portfolio_item.to_dict()})

    if request.method == 'DELETE':
        db.session.delete(portfolio_item)
        db.session.commit()
        return jsonify({"success": True})

@app.route('/api/tax-suggestions')
@login_required
def get_tax_suggestions():
    """Get personalized tax-saving suggestions"""
    user_salary = current_user.salary or 500000  # Default to 5L if not set
    
    # Get user's current investments
    portfolio_items = Portfolio.query.filter_by(user_id=current_user.id).all()
    investments = [item.to_dict() for item in portfolio_items]
    
    # Get tax suggestions from AI
    suggestions = enhanced_ai.get_tax_suggestions(user_salary, investments)
    
    # Save suggestions to database
    for suggestion in suggestions:
        existing = TaxSuggestion.query.filter_by(
            user_id=current_user.id, 
            category=suggestion['category']
        ).first()
        
        if not existing:
            tax_suggestion = TaxSuggestion(
                user_id=current_user.id,
                category=suggestion['category'],
                suggestion=suggestion['suggestion'],
                amount=suggestion['amount'],
                priority=suggestion['priority']
            )
            db.session.add(tax_suggestion)
    
    db.session.commit()
    
    return jsonify(suggestions)

@app.route('/api/budget-plan')
@login_required
def get_budget_plan():
    """Get comprehensive budget plan for debt repayment and goal achievement"""
    user_salary = current_user.salary or 500000
    
    # Get user's debts and goals
    debts = [d.to_dict() for d in Debt.query.filter_by(user_id=current_user.id).all()]
    goals = [g.to_dict() for g in Goal.query.filter_by(user_id=current_user.id).all()]
    
    # Calculate monthly expenses from recent transactions
    recent_transactions = Transaction.query.filter_by(
        user_id=current_user.id, 
        type='expense'
    ).filter(
        Transaction.date >= (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    ).all()
    
    monthly_expenses = sum(tx.amount for tx in recent_transactions)
    
    # Get budget plan from AI
    budget_plan = enhanced_ai.create_budget_plan(user_salary, debts, goals, monthly_expenses)
    
    return jsonify(budget_plan)

@app.route('/api/investment-recommendations')
@login_required
def get_investment_recommendations():
    """Get personalized investment recommendations"""
    risk_profile = request.args.get('risk', 'moderate')
    amount = float(request.args.get('amount', 10000))
    age = int(request.args.get('age', 30))
    
    user_salary = current_user.salary or 500000
    
    # Get recommendations from AI
    recommendations = enhanced_ai.get_investment_recommendations(
        user_salary, risk_profile, amount, age
    )
    
    # Save recommendations to database
    for rec in recommendations:
        existing = InvestmentRecommendation.query.filter_by(
            user_id=current_user.id,
            investment_type=rec['investment_type']
        ).first()
        
        if not existing:
            investment_rec = InvestmentRecommendation(
                user_id=current_user.id,
                investment_type=rec['investment_type'],
                recommendation=rec['recommendation'],
                amount=rec['amount'],
                risk_level=rec['risk_level'],
                expected_return=rec['expected_return']
            )
            db.session.add(investment_rec)
    
    db.session.commit()
    
    return jsonify(recommendations)

@app.route('/api/ai-chat', methods=['POST'])
@login_required
def ai_chat():
    """Chat with AI financial advisor"""
    data = request.json or {}
    message = data.get('message', '').strip()
    
    if not message:
        return jsonify({"error": "Message is required"}), 400
    
    # Get user context
    user_context = {
        'salary': current_user.salary or 500000,
        'balance': current_user.starting_balance or 0,
        'age': 30  # Default age, could be added to user profile
    }
    
    # Get AI response
    ai_response = enhanced_ai.chat_with_ai(message, user_context)
    
    # Save chat message
    chat_message = ChatMessage(
        user_id=current_user.id,
        message=message,
        response=ai_response
    )
    db.session.add(chat_message)
    db.session.commit()
    
    return jsonify({
        "success": True,
        "response": ai_response,
        "message_id": chat_message.id
    })


@app.route('/api/chat-history')
@login_required
def get_chat_history():
    """Get user's chat history with AI"""
    messages = ChatMessage.query.filter_by(user_id=current_user.id).order_by(ChatMessage.created_at.desc()).limit(50).all()
    return jsonify([msg.to_dict() for msg in messages])

@app.route('/api/clear-chat', methods=['POST'])
@login_required
def clear_chat():
    ChatMessage.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    return jsonify({"success": True, "message": "Chat history cleared."})


@app.route('/api/portfolio-summary')
@login_required
def get_portfolio_summary():
    """Get portfolio summary with live stock data"""
    portfolio_items = Portfolio.query.filter_by(user_id=current_user.id).all()
    
    if not portfolio_items:
        return jsonify({"message": "No portfolio items found"})
    
    total_invested = sum(item.avg_price * item.shares for item in portfolio_items)
    total_market_value = 0
    total_unrealized_pnl = 0
    
    portfolio_data = []
    
    for item in portfolio_items:
        stock_data = get_indian_stock_data(item.symbol)
        if "error" not in stock_data:
            current_price = stock_data.get("current_price", 0)
            market_value = current_price * item.shares
            unrealized_pnl = (current_price - item.avg_price) * item.shares
            
            total_market_value += market_value
            total_unrealized_pnl += unrealized_pnl
            
            portfolio_data.append({
                "symbol": item.symbol,
                "shares": item.shares,
                "avg_price": item.avg_price,
                "current_price": current_price,
                "market_value": market_value,
                "unrealized_pnl": unrealized_pnl,
                "pnl_percentage": (unrealized_pnl / (item.avg_price * item.shares) * 100) if item.avg_price > 0 else 0,
                "company_name": stock_data.get("company_name", "Unknown")
            })
        else:
            portfolio_data.append({
                "symbol": item.symbol,
                "shares": item.shares,
                "avg_price": item.avg_price,
                "current_price": 0,
                "market_value": 0,
                "unrealized_pnl": 0,
                "pnl_percentage": 0,
                "company_name": "Unknown"
            })
    
    return jsonify({
        "portfolio_items": portfolio_data,
        "summary": {
            "total_invested": total_invested,
            "total_market_value": total_market_value,
            "total_unrealized_pnl": total_unrealized_pnl,
            "overall_return_percentage": (total_unrealized_pnl / total_invested * 100) if total_invested > 0 else 0
        }
    })
    

with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=False)
