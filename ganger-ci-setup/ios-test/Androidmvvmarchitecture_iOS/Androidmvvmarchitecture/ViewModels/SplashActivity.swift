// Source: SplashActivity.java (rule-based translation, review before shipping)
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

final class SplashActivity {

    
    public int getBindingVariable() {
        return BR.viewModel;
    }

    
    public int getLayoutId() {
        return R.layout.activity_splash;
    }

    
    public void openLoginActivity() {
        Intent intent = LoginActivity.newIntent(SplashActivity.self);
        // TODO(manual): navigation (was: startActivity(intent);)
        finish();
    }

    
    public void openMainActivity() {
        Intent intent = MainActivity.newIntent(SplashActivity.self);
        // TODO(manual): navigation (was: startActivity(intent);)
        finish();
    }

    
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        mViewModel.setNavigator(self);
        mViewModel.startSeeding();
    }

    
    public void performDependencyInjection(ActivityComponent buildComponent) {
        buildComponent.inject(self);
    }
}
