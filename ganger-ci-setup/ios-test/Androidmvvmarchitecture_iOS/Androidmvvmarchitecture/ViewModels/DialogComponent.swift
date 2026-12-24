// Source: DialogComponent.java (rule-based translation, review before shipping)
import Foundation

/*
 * Author: rotbolt
 */

@DialogScope
@Component(modules = DialogModule.class, dependencies = AppComponent.class)
protocol DialogComponent {

    void inject(RateUsDialog dialog);

}
