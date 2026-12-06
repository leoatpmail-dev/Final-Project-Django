from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
import datetime

from .models import ShippingAddress, UserProfile


class RegistrationForm(forms.ModelForm):
    email = forms.EmailField(label='Електронна пошта')
    first_name = forms.CharField(label="Ім'я", max_length=150)
    last_name = forms.CharField(label='Прізвище', max_length=150)
    password1 = forms.CharField(
        label='Пароль',
        strip=False,
        widget=forms.PasswordInput,
    )
    password2 = forms.CharField(
        label='Підтвердження пароля',
        strip=False,
        widget=forms.PasswordInput,
    )

    class Meta:
        model = get_user_model()
        fields = ('username', 'first_name', 'last_name', 'email')
        labels = {'username': "Ім'я користувача"}

    def clean_password2(self):
        password1 = self.cleaned_data.get('password1')
        password2 = self.cleaned_data.get('password2')
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError('Паролі не співпадають.')
        return password2

    def clean_password1(self):
        password = self.cleaned_data.get('password1')
        if password:
            validate_password(password)
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        if commit:
            user.save()
        return user


class ProfileForm(forms.ModelForm):
    class Meta:
        model = get_user_model()
        fields = ('first_name', 'last_name', 'email')
        labels = {
            'first_name': "Ім'я",
            'last_name': 'Прізвище',
            'email': 'Електронна пошта',
        }

    def clean_email(self):
        email = self.cleaned_data['email'].strip()
        if not email:
            raise forms.ValidationError('Вкажіть електронну пошту.')
        if get_user_model().objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Користувач із такою електронною поштою вже існує.')
        return email


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ('profile_picture', 'phone', 'birth_date', 'bio')
        labels = {
            'phone': 'Телефон',
            'birth_date': 'Дата народження',
            'bio': 'Про себе',
        }
        widgets = {
            'birth_date': forms.DateInput(attrs={'type': 'date'}),
            'bio': forms.Textarea(attrs={'rows': 4}),
        }

    phone = forms.CharField(
        required=False,
        max_length=13,
        validators=[RegexValidator(r'^\+?[0-9 ()-]{7,13}$', 'Введіть коректний номер телефону.')],
    )

    def clean_birth_date(self):
        birth_date = self.cleaned_data.get('birth_date')
        if birth_date and birth_date > datetime.date.today():
            raise forms.ValidationError('Дата народження не може бути в майбутньому.')
        return birth_date

    def clean_profile_picture(self):
        image = self.cleaned_data.get('profile_picture')
        if image and getattr(image, 'size', 0) > 5 * 1024 * 1024:
            raise forms.ValidationError('Розмір зображення не має перевищувати 5 МБ.')
        return image


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = ShippingAddress
        fields = ('name', 'city', 'address', 'postal_code')

    def clean(self):
        cleaned_data = super().clean()
        for field_name in ('name', 'city', 'address', 'postal_code'):
            value = cleaned_data.get(field_name)
            if value:
                cleaned_data[field_name] = value.strip()
        return cleaned_data
