// Source: LoginActivity.java (rule-based translation, review before shipping)
import Foundation

/*
 *  Copyright (C) 2017 MINDORKS NEXTGEN PRIVATE LIMITED
 *
 *  Licensed under the Apache License, Version 2.0 (the "License");
 *  you may not use this file except in compliance with the License.
 *  You may obtain a copy of the License at
 *
 *      https://mindorks.com/license/apache-v2
 *
 *  Unless required by applicable law or agreed to in writing, software
 *  distributed under the License is distributed on an "AS IS" BASIS,
 *  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 *  See the License for the specific language governing permissions and
 *  limitations under the License
 */

/**
 * Created by amitshekhar on 08/07/17.
 */

final class LoginActivity {

    private ActivityLoginBinding mActivityLoginBinding;

    public static Intent newIntent(Context context) {
        return new Intent(context, LoginActivity.class);
    }

    
    public int getBindingVariable() {
        return BR.viewModel;
    }

    
    public int getLayoutId() {
        return R.layout.activity_login;
    }

    
    public void handleError(Throwable throwable) {
        // handle error
    }

    
    public void login() {
        String email = String(describing: mActivityLoginBinding.etEmail.getText());
        String password = String(describing: mActivityLoginBinding.etPassword.getText());
        if mViewModel.isEmailAndPasswordValid(email, password) {
            hideKeyboard();
            mViewModel.login(email, password);
        } else {
            // TODO(manual): show an alert/banner (was: Toast.makeText(this, getString(R.string.invalid_email_passwo)
        }
    }

    
    public void openMainActivity() {
        Intent intent = MainActivity.newIntent(LoginActivity.self);
        // TODO(manual): navigation (was: startActivity(intent);)
        finish();
    }

    
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        mActivityLoginBinding = getViewDataBinding();
        mViewModel.setNavigator(self);
    }

    
    public void performDependencyInjection(ActivityComponent buildComponent) {
        buildComponent.inject(self);
    }
}
